"""Serveur HTTP de l'interface web (bibliothèque standard uniquement).

* ``GET /``                         interface (HTML/JS/CSS statiques, sans CDN)
* ``GET /api/meta``                 listes des filtres, période couverte, état des collectes
* ``GET /api/report?type=...``      rapport à la demande (JSON)
* ``GET /api/export?type=...&format=xlsx|csv|json``   téléchargement ; ``type=full`` = classeur complet

* ``POST /api/login`` · ``POST /api/logout`` · ``GET /api/me``   authentification (mode ldap)
* ``GET|POST /api/admin/servers`` · ``POST /api/admin/autodesk-import``   administration (rôle admin)
* ``GET|POST /api/admin/costs`` · ``GET /api/admin/projects`` · ``POST /api/admin/projects-import``
* ``GET|POST /api/admin/subscriptions``                       rapports planifiés (rôle admin)

Hors administration (rôle admin, voir web/admin.py), l'interface est en lecture seule. Par défaut le
serveur n'écoute que sur ``127.0.0.1`` (poste local). Pour un usage partagé
sur le réseau, activer l'authentification Windows/AD (``web.auth``) et HTTPS
(``web.tls_cert`` / ``web.tls_key``) : voir docs/AUTHENTIFICATION.md.
"""

from __future__ import annotations

import json
import logging
import socket
import ssl
import threading
import webbrowser
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse, urlsplit

from heptagoneslm import __version__
from heptagoneslm.config import AppConfig, ConfigError
from heptagoneslm.storage.db import Database
from heptagoneslm.web import access, admin, api, named, prefs
from heptagoneslm.web import roles
from heptagoneslm.web.auth import COOKIE_NAME, Auth, AuthError, UserInfo

log = logging.getLogger(__name__)
audit = logging.getLogger("heptagoneslm.audit")
LOOPBACK = ("127.0.0.1", "localhost", "::1")

STATIC_DIR = Path(__file__).resolve().parent / "static"
# Types explicites : sous Windows, le registre associe parfois .js à text/plain.
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
STATIC_FILES = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js",
                "/charts.js": "charts.js", "/style.css": "style.css", "/favicon.svg": "favicon.svg",
                "/login.html": "login.html", "/login.js": "login.js", "/theme.js": "theme.js",
                "/acces": "acces.html", "/acces.js": "acces.js"}
# Accessibles sans être connecté (page de connexion et ses ressources).
PUBLIC_PATHS = {"/login.html", "/login.js", "/style.css", "/favicon.svg", "/theme.js"}
# Accessibles à tout utilisateur authentifié, même sans rôle (test d'accès depuis un poste).
NO_ROLE_PATHS = {"/acces", "/acces.js", "/api/access-test", "/api/me"}
MAX_BODY = 8192


def _host_name(value: str) -> str:
    """Nom d'hôte d'un en-tête Host, sans le port (gère [::1]:8765)."""
    value = value.strip().lower()
    if value.startswith("["):
        return value[1:value.find("]")] if "]" in value else value
    return value.rsplit(":", 1)[0] if value.count(":") == 1 else value


def allowed_host_names(config: AppConfig, bind_host: str) -> set[str] | None:
    """Noms acceptés dans l'en-tête Host ; None = pas de contrôle (allowed_hosts: ["*"])."""
    web = config.web
    if "*" in web.allowed_hosts:
        return None
    names = {"localhost", "127.0.0.1", "::1"} | set(web.allowed_hosts)
    if web.public_url:
        names.add((urlsplit(web.public_url).hostname or "").lower())
    if bind_host not in ("0.0.0.0", "::", ""):
        names.add(bind_host.lower())
    else:  # écoute réseau : nom court, nom complet et adresses de la machine
        try:
            hostname = socket.gethostname()
            fqdn = socket.getfqdn()
            names |= {hostname.lower(), fqdn.lower()}
            names |= set(socket.gethostbyname_ex(hostname)[2])
        except OSError:
            pass
    names.discard("")
    return names


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Serveur multithread limité en nombre de requêtes simultanées (anti-épuisement)."""

    daemon_threads = True

    def __init__(self, *args, max_connections: int = 64, **kwargs):
        self._slots = threading.BoundedSemaphore(max_connections)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            log.warning("Trop de connexions simultanées : %s refusé", client_address[0])
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class HeptagonesLMHandler(BaseHTTPRequestHandler):
    # Pas de numéro de version (ni Python) dans l'en-tête Server.
    server_version = "HeptagonesLM"
    sys_version = ""
    config: AppConfig  # injectés par make_server
    auth: Auth
    tls: bool = False
    allowed_hosts: set[str] | None = None
    config_path: str | None = None    # heptagoneslm.yaml (page Administration)
    timeout = 30  # délai de lecture d'une requête (s) : coupe les connexions lentes

    def version_string(self) -> str:
        return self.server_version

    # -- utilitaires -----------------------------------------------------

    def log_message(self, fmt: str, *args) -> None:  # journalisation via logging
        log.debug("%s - %s", self.address_string(), fmt % args)

    def _send(self, status: int, body: bytes, content_type: str, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")
        if self.tls:
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, payload, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _db(self) -> Database:
        return Database(self.config.database.connection_string)

    # -- authentification -----------------------------------------------------

    @property
    def client_ip(self) -> str:
        return self.client_address[0]

    def _token(self) -> str | None:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie") or "")
        except Exception:
            return None
        morsel = cookie.get(COOKIE_NAME)
        return morsel.value if morsel else None

    def current_user(self) -> UserInfo | None:
        """Utilisateur authentifié, ou None. Sans authentification : utilisateur local."""
        if not self.auth.enabled:
            return UserInfo(username="local")
        if self.auth.mode == "header":
            user = self.auth.user_from_header(self.headers, self.client_ip)
            if user:
                access.remember_method(user.username, self.headers.get(access.METHOD_HEADER))
            return user
        session = self.auth.sessions.get(self._token())
        return session.user if session else None

    def _access_info(self, user: UserInfo) -> dict:
        """Ce que HeptagonesLM voit de l'utilisateur (page de test d'accès /acces)."""
        trusted = self.auth.mode == "header" and self.client_ip in self.auth.cfg.trusted_proxies
        if self.auth.mode == "header":
            method = access.last_method(user.username) or "Windows (méthode non déterminée)"
        elif self.auth.mode == "ldap":
            method = "Identifiants Windows (formulaire)"
        else:
            method = "Aucune (poste local)"
        client = access.client_address(self.headers, self.client_ip, trusted)
        display_name, department = user.display_name, user.department
        if not display_name:                 # authentification IIS : nom complet du référentiel (import-users)
            try:
                with self._db() as db:
                    rows = db.query_dicts("SELECT display_name, department FROM app_user WHERE LOWER(username) = ?",
                                          (user.username.lower(),))
                if rows:
                    display_name, department = rows[0]["display_name"], department or rows[0]["department"]
            except Exception:            # base indisponible : le test d'accès reste possible
                log.warning("Référentiel utilisateurs indisponible pour le test d'accès", exc_info=True)
        return {"user": user.username, "display_name": display_name, "department": department,
                "auth": self.auth.mode, "method": method, "client": client,
                "workstation": access.workstation_of(client),
                "browser": access.browser_of(self.headers.get("User-Agent") or "")}

    def _cookie(self, value: str, max_age: int) -> str:
        secure = "; Secure" if self.tls else ""
        return f"{COOKIE_NAME}={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}{secure}"

    def _forbidden(self, path: str, message: str) -> None:
        if path.startswith("/api/"):
            return self._json({"error": message}, HTTPStatus.FORBIDDEN)
        return self._send(HTTPStatus.FORBIDDEN, message.encode("utf-8"), "text/plain; charset=utf-8")

    def _deny(self, path: str) -> None:
        if path.startswith("/api/"):
            return self._json({"error": "Authentification requise", "login": self.auth.mode == "ldap"},
                              HTTPStatus.UNAUTHORIZED)
        if self.auth.mode == "ldap":
            return self._send(HTTPStatus.FOUND, b"", "text/plain", {"Location": "login.html"})
        body = "Accès refusé : utilisateur non authentifié ou non autorisé.".encode("utf-8")
        return self._send(HTTPStatus.FORBIDDEN, body, "text/plain; charset=utf-8")

    def _host_ok(self) -> bool:
        """Refuse les requêtes dont l'en-tête Host n'est pas un nom attendu (DNS rebinding)."""
        if self.allowed_hosts is None:
            return True
        host = _host_name(self.headers.get("Host") or "")
        if host in self.allowed_hosts:
            return True
        log.warning("Requête refusée : en-tête Host inattendu %r depuis %s", host[:100], self.client_ip)
        self._json({"error": "Nom d'hôte non autorisé (web.allowed_hosts)"}, HTTPStatus.MISDIRECTED_REQUEST)
        return False

    def _internal_error(self, exc: Exception) -> None:
        # Détail uniquement dans le journal du serveur, jamais renvoyé au client.
        log.exception("Erreur sur %s", self.path)
        self._json({"error": "Erreur interne (détail dans le journal du serveur)"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise api.ParamError("Content-Length invalide") from None
        if not 0 <= length <= MAX_BODY:
            raise api.ParamError("Taille de requête invalide")
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            raise api.ParamError("JSON invalide") from None
        if not isinstance(data, dict):
            raise api.ParamError("Objet JSON attendu")
        return data

    def _same_origin(self) -> bool:
        """En-tête personnalisé : un autre site ne peut pas l'ajouter sans pré-requête CORS (refusée)."""
        return self.headers.get("X-HeptagonesLM") == "1"

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if not self._host_ok():
            return
        try:
            if path == "/api/login":
                if self.auth.mode != "ldap":
                    return self._json({"error": "Connexion par formulaire non activée"}, HTTPStatus.NOT_FOUND)
                if not self._same_origin():      # connexion forcée depuis un autre site (login CSRF)
                    return self._json({"error": "Requête refusée"}, HTTPStatus.FORBIDDEN)
                body = self._read_json()
                try:
                    session = self.auth.login(str(body.get("username", "")), str(body.get("password", "")),
                                              self.client_ip)
                except AuthError as exc:
                    return self._json({"error": str(exc)}, HTTPStatus.UNAUTHORIZED)
                payload = json.dumps({"ok": True, "user": session.user.username,
                                      "display_name": session.user.display_name}).encode("utf-8")
                return self._send(200, payload, "application/json; charset=utf-8", {
                    "Set-Cookie": self._cookie(session.token, int(self.auth.cfg.session_hours * 3600)),
                    "Cache-Control": "no-store",
                })
            if path == "/api/access-test":
                if not self._same_origin():
                    return self._json({"error": "Requête refusée"}, HTTPStatus.FORBIDDEN)
                user = self.current_user()
                if user is None:
                    return self._deny(path)
                body = self._read_json()
                info = self._access_info(user)
                entry = access.make_entry(info["user"], info["display_name"], info["method"], info["client"],
                                          info["workstation"], info["browser"], body.get("prompted"))
                access.record(access.results_path(self.config.log_file), entry)
                audit.info("Test d'accès : %s depuis %s (%s, %s, mot de passe demandé : %s)", entry["user"],
                           entry["workstation"] or entry["client"], entry["browser"], entry["method"],
                           {True: "oui", False: "non"}.get(entry["prompted"], "?"))
                return self._json({"ok": True, "entry": entry})
            if path == "/api/prefs":
                if not self._same_origin():
                    return self._json({"error": "Requête refusée"}, HTTPStatus.FORBIDDEN)
                user = self.current_user()
                if user is None:
                    return self._deny(path)
                action = str(self._read_json().get("onboarding", ""))
                if action not in ("done", "reset"):
                    return self._json({"error": "Action inconnue"}, HTTPStatus.BAD_REQUEST)
                with self._db() as db:
                    return self._json(prefs.set_onboarding(db, user.username, action == "done"))
            if path.startswith("/api/admin/"):
                return self._admin_post(path)
            if path == "/api/logout":
                if not self._same_origin():      # déconnexion forcée depuis un autre site
                    return self._json({"error": "Requête refusée"}, HTTPStatus.FORBIDDEN)
                token = self._token()
                session = self.auth.sessions.get(token)
                if session:
                    audit.info("Déconnexion : %s", session.user.username)
                self.auth.sessions.delete(token)
                return self._send(200, b'{"ok": true}', "application/json; charset=utf-8",
                                  {"Set-Cookie": self._cookie("", 0), "Cache-Control": "no-store"})
            self._json({"error": "Introuvable"}, HTTPStatus.NOT_FOUND)
        except api.ParamError as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:  # pragma: no cover - diagnostic
            self._internal_error(exc)

    # -- routes ------------------------------------------------------------

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        url = urlparse(self.path)
        if not self._host_ok():
            return
        try:
            if url.path in PUBLIC_PATHS:
                return self._static(STATIC_FILES[url.path])
            user = self.current_user()
            if user is None:
                return self._deny(url.path)
            try:
                access = roles.resolve(user, self.config.web.roles, self.auth.mode)
            except roles.Forbidden as exc:
                if url.path not in NO_ROLE_PATHS:
                    audit.warning("Accès refusé (aucun rôle) : %s depuis %s", user.username, self.client_ip)
                    return self._forbidden(url.path, str(exc))
                access = None
            if url.path in STATIC_FILES:
                return self._static(STATIC_FILES[url.path])
            if url.path == "/api/me":
                return self._json({"auth": self.auth.mode, "user": user.username,
                                   "display_name": user.display_name, "department": user.department,
                                   "groups": len(user.groups or []),
                                   "access": access.as_dict() if access else None})
            if url.path == "/api/access-test":
                return self._json(self._access_info(user))
            query = parse_qs(url.query, keep_blank_values=True)
            if url.path == "/api/meta":
                with self._db() as db:
                    return self._json({**roles.filter_meta(named.meta_extend(db, api.meta(db)), access),
                                       "version": __version__,
                                       "demo": self.config.web.demo, "access": access.as_dict(),
                                       "admin": self._is_admin(access),
                                       "reports": {k: v[0] for k, v in api.REPORTS.items()}})
            if url.path == "/api/prefs":
                with self._db() as db:
                    return self._json(prefs.get(db, user.username))
            if url.path == "/api/admin/checklist":
                if not self._is_admin(access):
                    return self._forbidden(url.path, "Réservé aux administrateurs de HeptagonesLM")
                with self._db() as db:
                    return self._json(prefs.checklist(self.config, db, named.meta_extend(db, api.meta(db))))
            if url.path == "/api/admin/servers":
                if not self._is_admin(access):
                    return self._forbidden(url.path, "Réservé aux administrateurs de HeptagonesLM")
                with self._db() as db:
                    collections = api.collections_status(db)
                return self._json(admin.list_servers(self.config_path, collections))
            if url.path == "/api/admin/costs":
                if not self._is_admin(access):
                    return self._forbidden(url.path, "Réservé aux administrateurs de HeptagonesLM")
                with self._db() as db:
                    products = [x["name"] for x in named.meta_extend(db, api.meta(db))["products"]
                                if named.SERVER in x.get("servers", [])]
                return self._json(admin.list_costs(self.config_path, products))
            if url.path in ("/api/admin/projects", "/api/admin/subscriptions"):
                if not self._is_admin(access):
                    return self._forbidden(url.path, "Réservé aux administrateurs de HeptagonesLM")
                if url.path == "/api/admin/subscriptions":
                    return self._json(admin.list_subscriptions(self.config_path))
                from heptagoneslm import projects

                with self._db() as db:
                    return self._json({"projects": [{**r, "updated_at": api._iso(r["updated_at"])}
                                                    for r in projects.summary(db)],
                                       "rules": [r.project for r in self.config.projects]})
            if url.path == "/api/report":
                params = roles.restrict(api.params_from_config(query, self.config), access)
                with self._db() as db:
                    return self._json(api.run_report(db, (query.get("type") or ["summary"])[0], params))
            if url.path == "/api/export":
                params = roles.restrict(api.params_from_config(query, self.config), access)
                fmt = (query.get("format") or ["xlsx"])[0]
                rtype = (query.get("type") or ["summary"])[0]
                with self._db() as db:
                    content, filename, ctype = api.export(db, rtype, params, fmt)
                audit.info("Export %s (%s) par %s depuis %s — %s", rtype, fmt, user.username, self.client_ip,
                           params.describe())
                return self._send(200, content, ctype, {
                    "Content-Disposition": f"attachment; filename=\"{filename}\"; filename*=UTF-8''{quote(filename)}",
                    "Cache-Control": "no-store",
                })
            self._json({"error": "Introuvable"}, HTTPStatus.NOT_FOUND)
        except api.ParamError as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except PermissionError as exc:       # roles.Forbidden : demande hors du périmètre du rôle
            audit.warning("Accès refusé : %s depuis %s — %s", getattr(user, "username", "?"), self.client_ip, exc)
            self._json({"error": str(exc)}, HTTPStatus.FORBIDDEN)
        except ImportError as exc:
            self._json({"error": f"Module manquant : {exc.name} (pip install {exc.name})"},
                       HTTPStatus.INTERNAL_SERVER_ERROR)
        except Exception as exc:  # pragma: no cover - diagnostic
            self._internal_error(exc)

    # -- administration ------------------------------------------------------

    def _is_admin(self, access) -> bool:
        return bool(access and access.role in ("admin", "local") and self.config_path and not self.config.web.demo)

    def _admin_post(self, path: str) -> None:
        if not self._same_origin():
            return self._json({"error": "Requête refusée"}, HTTPStatus.FORBIDDEN)
        user = self.current_user()
        if user is None:
            return self._deny(path)
        try:
            role = roles.resolve(user, self.config.web.roles, self.auth.mode)
        except roles.Forbidden as exc:
            return self._forbidden(path, str(exc))
        if not self._is_admin(role):
            audit.warning("Administration refusée : %s depuis %s (%s)", user.username, self.client_ip, path)
            return self._forbidden(path, "Réservé aux administrateurs de HeptagonesLM")
        backups = str(Path(self.config.log_file).parent) if self.config.log_file else None
        try:
            if path == "/api/admin/servers":
                body = self._read_json()
                action, server = body.get("action"), body.get("server") or {}
                if action == "test":
                    return self._json(admin.test_server(self.config_path, server))
                if action == "save":
                    saved = admin.save_server(self.config_path, server, body.get("original") or None, backups)
                    audit.info("Administration : serveur %s %s (%s) par %s depuis %s", saved["name"],
                               "modifié" if body.get("original") else "ajouté", saved["port_at_host"], user.username,
                               self.client_ip)
                    return self._json({"ok": True, "server": saved})
                if action == "delete":
                    admin.delete_server(self.config_path, str(body.get("original") or ""), backups)
                    audit.info("Administration : serveur %s supprimé par %s depuis %s", body.get("original"),
                               user.username, self.client_ip)
                    return self._json({"ok": True})
                raise admin.AdminError("Action inconnue")
            if path == "/api/admin/costs":
                body = self._read_json() or {}
                count = admin.save_costs(self.config_path, body.get("costs") or {}, backups,
                                         body.get("renewals") if isinstance(body.get("renewals"), dict) else None)
                self._reload_config()
                audit.info("Administration : coûts des licences Autodesk enregistrés (%d produits) par %s depuis %s",
                           count, user.username, self.client_ip)
                return self._json({"ok": True, "count": count})
            if path == "/api/admin/subscriptions":
                body = self._read_json() or {}
                action, entry = body.get("action"), body.get("subscription") or {}
                if action == "save":
                    saved = admin.save_subscription(self.config_path, entry, body.get("original") or None, backups)
                    self._reload_config()
                    audit.info("Administration : rapport planifié « %s » %s par %s depuis %s", saved["name"],
                               "modifié" if body.get("original") else "ajouté", user.username, self.client_ip)
                    return self._json({"ok": True, "subscription": saved})
                if action == "delete":
                    admin.delete_subscription(self.config_path, str(body.get("original") or ""), backups)
                    self._reload_config()
                    audit.info("Administration : rapport planifié « %s » supprimé par %s depuis %s", body.get("original"),
                               user.username, self.client_ip)
                    return self._json({"ok": True})
                if action == "test":
                    from heptagoneslm import mailer

                    to = admin._list(body.get("to"))
                    if not to or not all(admin.EMAIL_RE.match(x) for x in to):
                        raise admin.AdminError("Adresse d'essai invalide")
                    sub = admin.subscription_from_entry(self.config_path, entry)
                    try:
                        with self._db() as db:
                            result = mailer.deliver(self.config, db, sub, override_to=to)
                    except ImportError as exc:
                        raise admin.AdminError(f"Module manquant : {exc.name}") from None
                    except Exception as exc:          # données, classeur… : message affiché, détail au journal
                        log.exception("Essai du rapport « %s » impossible", sub.name)
                        raise admin.AdminError(f"Rapport non préparé : {exc}") from None
                    audit.info("Administration : essai du rapport « %s » vers %s par %s (%s)", sub.name, ", ".join(to),
                               user.username, result.status)
                    return self._json({"ok": result.status == "SENT", "message": result.detail})
                raise admin.AdminError("Action inconnue")
            if path == "/api/admin/projects-import":
                length = self._upload_length()
                name = unquote(self.headers.get("X-Filename") or "")
                data = self.rfile.read(length)
                with self._db() as db:
                    result = admin.import_projects(db, name, data, self.headers.get("X-Replace") == "1")
                audit.info("Administration : projets importés (%s, %d utilisateurs) par %s depuis %s", result["file"],
                           result["users"], user.username, self.client_ip)
                return self._json(result)
            if path == "/api/admin/autodesk-import":
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if not 0 < length <= admin.UPLOAD_MAX:
                    raise admin.AdminError("Fichier vide ou trop volumineux (25 Mo au plus)")
                name = unquote(self.headers.get("X-Filename") or "")
                data = self.rfile.read(length)
                with self._db() as db:
                    result = admin.import_autodesk(db, name, data)
                audit.info("Administration : export Autodesk %s importé par %s depuis %s (%s)", result.get("file"),
                           user.username, self.client_ip, result.get("status"))
                return self._json(result)
            return self._json({"error": "Introuvable"}, HTTPStatus.NOT_FOUND)
        except admin.AdminError as exc:
            return self._json({"error": str(exc)}, HTTPStatus.UNPROCESSABLE_ENTITY)

    def _upload_length(self) -> int:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 < length <= admin.UPLOAD_MAX:
            raise admin.AdminError("Fichier vide ou trop volumineux (25 Mo au plus)")
        return length

    def _reload_config(self) -> None:
        """Rapports suivants : configuration enregistrée prise en compte sans redémarrer l'interface."""
        try:
            from heptagoneslm.config import load_config

            type(self).config = load_config(self.config_path)
        except (ConfigError, OSError):
            log.warning("Configuration non relue après son enregistrement", exc_info=True)

    def _static(self, name: str) -> None:
        path = STATIC_DIR / name
        if not path.is_file():
            return self._json({"error": "Introuvable"}, HTTPStatus.NOT_FOUND)
        ctype = CONTENT_TYPES.get(path.suffix, "application/octet-stream")
        self._send(200, path.read_bytes(), ctype, {"Cache-Control": "no-cache"})


def check_security(config: AppConfig, host: str) -> None:
    """Refuse les configurations qui exposeraient des mots de passe en clair."""
    auth = config.web.auth
    tls = bool(config.web.tls_cert)
    remote = host not in LOOPBACK
    if auth.mode == "ldap" and remote and not tls and not config.web.allow_insecure_http:
        raise ConfigError(
            "Connexion AD sur le réseau sans HTTPS : les mots de passe circuleraient en clair. "
            "Renseigner web.tls_cert / web.tls_key (ou web.allow_insecure_http: true, déconseillé)."
        )
    if auth.mode == "none" and remote:
        log.warning("Interface accessible depuis le réseau (%s) SANS authentification", host)
    if auth.mode == "header" and remote:
        log.warning("Mode header : l'en-tête %s n'est accepté que depuis %s ; "
                    "réserver l'accès direct au reverse proxy", auth.header_name, ", ".join(auth.trusted_proxies))


def _ssl_context(config: AppConfig) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(config.web.tls_cert, config.web.tls_key)
    return ctx


def make_server(config: AppConfig, host: str = "127.0.0.1", port: int = 8765, port_attempts: int = 10,
                auth: Auth | None = None, config_path: str | None = None) -> ThreadingHTTPServer:
    """Crée le serveur (HTTPS si un certificat est configuré) ; si le port est occupé, essaie les suivants."""
    check_security(config, host)
    tls = bool(config.web.tls_cert)
    handler = type("BoundHeptagonesLMHandler", (HeptagonesLMHandler,), {
        "config": config, "auth": auth or Auth(config.web.auth), "tls": tls,
        "allowed_hosts": allowed_host_names(config, host), "timeout": config.web.request_timeout_s,
        "config_path": str(config_path) if config_path else None,
    })
    last_error: OSError | None = None
    for candidate in range(port, port + max(1, port_attempts)):
        try:
            httpd = BoundedThreadingHTTPServer((host, candidate), handler,
                                               max_connections=config.web.max_connections)
            if tls:
                # Poignée de main TLS différée au thread de la requête (un client lent ne bloque pas les autres).
                httpd.socket = _ssl_context(config).wrap_socket(
                    httpd.socket, server_side=True, do_handshake_on_connect=False)
            return httpd
        except OSError as exc:
            last_error = exc
            if port == 0:
                break
    raise OSError(f"Impossible d'ouvrir le port {port} (ni les suivants) : {last_error}")


def serve(config: AppConfig, host: str | None = None, port: int | None = None, open_browser: bool = False,
          config_path: str | None = None) -> None:
    host = host or config.web.host
    port = port or config.web.port
    httpd = make_server(config, host, port, config_path=config_path)
    real_port = httpd.server_address[1]
    shown_host = "localhost" if host in ("127.0.0.1", "0.0.0.0", "::") else host
    scheme = "https" if config.web.tls_cert else "http"
    url = f"{scheme}://{shown_host}:{real_port}/"
    auth_label = {"none": "sans authentification", "ldap": "connexion Windows/AD",
                  "header": "authentification unique (reverse proxy)"}[config.web.auth.mode]
    print(f"Interface HeptagonesLM : {url}  ({auth_label} — Ctrl+C pour arrêter)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt de l'interface.")
    finally:
        httpd.server_close()
