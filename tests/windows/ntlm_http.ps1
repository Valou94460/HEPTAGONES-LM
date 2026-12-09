# Requête HTTP authentifiée par NTLM (client .NET, SSPI Windows) pour les contrôles de la CI.
# Remplace « curl --ntlm » : les images Windows récentes fournissent un curl sans NTLM.
#   Invoke-Ntlm -Url https://hote/api/me -Credential "utilisateur:motdepasse" [-OutFile me.json]
#               [-Headers @{ "X-HeptagonesLM" = "1" }] [-Method POST -Body '{"a":1}' -ContentType application/json]
# Retourne le code HTTP (chaîne), comme « curl -w %{http_code} ».
function Invoke-Ntlm {
  param([Parameter(Mandatory)][string]$Url, [Parameter(Mandatory)][string]$Credential, [string]$OutFile,
        [hashtable]$Headers = @{}, [string]$Method = "GET", [string]$Body, [string]$ContentType = "application/json")
  $i = $Credential.IndexOf(":")
  $user = $Credential.Substring(0, $i); $pass = $Credential.Substring($i + 1); $domain = ""
  if ($user.Contains("\")) { $domain, $user = $user.Split("\", 2) }
  $cache = [System.Net.CredentialCache]::new()
  $cache.Add([Uri]$Url, "NTLM", [System.Net.NetworkCredential]::new($user, $pass, $domain))
  $handler = [System.Net.Http.HttpClientHandler]::new()
  $handler.Credentials = $cache
  $handler.ServerCertificateCustomValidationCallback = [System.Net.Http.HttpClientHandler]::DangerousAcceptAnyServerCertificateValidator
  $client = [System.Net.Http.HttpClient]::new($handler)
  try {
    $req = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::new($Method), $Url)
    foreach ($k in $Headers.Keys) { [void]$req.Headers.TryAddWithoutValidation($k, [string]$Headers[$k]) }
    if ($PSBoundParameters.ContainsKey("Body")) {
      $req.Content = [System.Net.Http.StringContent]::new($Body, [System.Text.Encoding]::UTF8, $ContentType)
    }
    $resp = $client.SendAsync($req).GetAwaiter().GetResult()
    $text = $resp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    if ($OutFile) { Set-Content -Path $OutFile -Value $text -Encoding utf8 -NoNewline }
    return [string][int]$resp.StatusCode
  } finally { $client.Dispose() }
}
