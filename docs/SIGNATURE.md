# Signature des exécutables

`HeptagonesLM-Setup.exe` et `HeptagonesLM.exe` (embarqué dans le Setup) sont signés (Authenticode,
SHA-256, horodatage RFC 3161) par le certificat de l'éditeur **HEPTAGONES**. C'est un certificat
**auto-signé** : il prouve que le fichier n'a pas été modifié depuis sa publication et qu'il vient bien
de l'éditeur, mais Windows ne le connaît pas d'avance. Sa partie publique, `HeptagonesLM.cer`, est jointe
à chaque version (page de la release et paquet `.zip`), avec son empreinte dans `CERTIFICAT.txt`.

| Poste | Résultat au lancement |
|---|---|
| Certificat diffusé (GPO ou import manuel, § 2) | Éditeur **HEPTAGONES** reconnu, aucune alerte « éditeur inconnu » |
| Certificat non diffusé | Alerte SmartScreen possible : « Informations complémentaires » › « Exécuter quand même » |

## 1. Vérifier un fichier téléchargé

```powershell
Get-FileHash .\HeptagonesLM-Setup.exe -Algorithm SHA256        # doit correspondre à SHA256SUMS
Get-AuthenticodeSignature .\HeptagonesLM-Setup.exe | Format-List Status, SignerCertificate, TimeStamperCertificate
```

`SignerCertificate` doit avoir le sujet `CN=HEPTAGONES` et l'empreinte (`Thumbprint`) indiquée dans
`CERTIFICAT.txt` (format `SHA1 Fingerprint=AA:BB:…`, mêmes caractères sans les « : »). Tant que le
certificat n'est pas approuvé sur le poste, `Status` vaut `UnknownError` (chaîne non approuvée) : c'est
attendu ; après le § 2, il vaut `Valid`. `HashMismatch` signifie que le fichier a été modifié : ne pas
l'exécuter.

## 2. Faire reconnaître l'éditeur sur les postes (service informatique)

Vérifier d'abord l'empreinte de `HeptagonesLM.cer` (double-clic › Détails › Empreinte numérique, ou
`(Get-PfxCertificate .\HeptagonesLM.cer).Thumbprint`) : elle doit correspondre à `CERTIFICAT.txt` et à la
signature des exécutables (§ 1).

**Par GPO (recommandé)** : Gestion des stratégies de groupe › stratégie liée aux serveurs concernés ›
Configuration ordinateur › Stratégies › Paramètres Windows › Paramètres de sécurité › Stratégies de clé
publique, importer `HeptagonesLM.cer` dans :

1. **Autorités de certification racines de confiance** ;
2. **Éditeurs approuvés**.

**Sur un seul serveur** (PowerShell administrateur) :

```powershell
Import-Certificate -FilePath .\HeptagonesLM.cer -CertStoreLocation Cert:\LocalMachine\Root
Import-Certificate -FilePath .\HeptagonesLM.cer -CertStoreLocation Cert:\LocalMachine\TrustedPublisher
```

Le certificat ne sert qu'à signer du code (usage « Signature du code ») : il ne permet pas de se faire
passer pour un site web. Pour le retirer : supprimer l'entrée `HEPTAGONES` des deux magasins (ou de la GPO).

## 3. Créer le certificat (éditeur, une fois tous les 5 ans)

Sur le PC de l'éditeur, dans PowerShell (pas besoin d'être administrateur) :

```powershell
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=HEPTAGONES, O=HEPTAGONES" `
  -KeyAlgorithm RSA -KeyLength 3072 -HashAlgorithm SHA256 -KeyExportPolicy Exportable `
  -CertStoreLocation Cert:\CurrentUser\My -NotAfter (Get-Date).AddYears(5)
$motDePasse = Read-Host "Mot de passe du fichier .pfx (long, à conserver)" -AsSecureString
$pfx = "$HOME\Desktop\HEPTAGONES-signature.pfx"
Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $motDePasse | Out-Null
[Convert]::ToBase64String([IO.File]::ReadAllBytes($pfx)) | Set-Clipboard
"Empreinte : $($cert.Thumbprint) - texte base64 copié dans le presse-papiers"
```

Puis sur GitHub, dépôt › **Settings › Secrets and variables › Actions › New repository secret** :

| Nom du secret | Valeur |
|---|---|
| `SIGN_PFX_BASE64` | coller le presse-papiers (texte base64 du `.pfx`) |
| `SIGN_PFX_PASSWORD` | le mot de passe saisi ci-dessus |

Enfin :

- conserver `HEPTAGONES-signature.pfx` et son mot de passe **hors du PC** (gestionnaire de mots de passe,
  clé USB rangée), puis supprimer le fichier du Bureau ; quiconque possède les deux peut signer au nom
  d'HEPTAGONES ;
- ne jamais déposer le `.pfx` dans le dépôt ni l'envoyer par e-mail.

La release suivante est signée automatiquement et joint `HeptagonesLM.cer` et `CERTIFICAT.txt`. Sans ces
secrets, la release sort non signée (avertissement dans le journal de construction) ; la CI des branches
signe alors avec un certificat de test jetable, jamais distribué.

## 4. Renouveler ou révoquer

- **Avant l'expiration** (5 ans) : recréer un certificat (§ 3), remplacer les deux secrets, publier une
  version ; diffuser le nouveau `HeptagonesLM.cer` (§ 2). Grâce à l'horodatage, les exécutables déjà
  signés restent valides après l'expiration.
- **Fichier `.pfx` perdu ou divulgué** : créer immédiatement un nouveau certificat, remplacer les
  secrets, publier une version, demander aux clients de **retirer l'ancien certificat** de leurs GPO et
  de diffuser le nouveau (un certificat auto-signé ne peut pas être révoqué à distance).
- **Passage à un certificat d'une autorité (OV / EV)** : mettre son `.pfx` dans les mêmes secrets ; plus
  aucune diffusion n'est nécessaire (l'alerte SmartScreen disparaît immédiatement en EV, après quelques
  centaines de téléchargements en OV) et `HeptagonesLM.cer` n'est plus joint.
