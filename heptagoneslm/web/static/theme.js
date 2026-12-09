/* Thème choisi (sombre par défaut, comme les autres applications HEPTAGONES ; clair ; auto = celui du système),
   appliqué avant le premier rendu, sans flash. */
"use strict";
try {
  const t = localStorage.getItem("heptagoneslm_theme");
  if (t === "light" || t === "dark" || t === "auto") document.documentElement.dataset.theme = t;
} catch (e) { /* stockage indisponible : thème sombre */ }
