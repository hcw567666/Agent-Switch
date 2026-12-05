$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot/.."
$wv="$env:TEMP/aswv"
$hash='EF128016DD1E51C59178C827ED5B8AA3322C57AFA8675D930F8109505542AD74'
if (!(Test-Path "$wv.zip")) {
 Invoke-WebRequest 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.2903.40/microsoft.web.webview2.1.0.2903.40.nupkg' -OutFile "$wv.zip"
}
if ((Get-FileHash "$wv.zip").Hash -ne $hash) {throw 'WebView2 package hash mismatch'}
Expand-Archive "$wv.zip" $wv -Force
$out="$PWD/dist/Agent Switch"
New-Item -ItemType Directory -Force $out | Out-Null
& .venv/Scripts/python -m PyInstaller --noconfirm --name switch-core --copy-metadata mcp --collect-data mcp --add-data "desktop/icons;desktop/icons" --add-data "desktop/mark.svg;desktop" --add-data "pi-extension.mjs;." --add-data "index.html;." --add-data "app.js;." --add-data "style.css;." desktop_service.py
if($LASTEXITCODE){throw 'Python build failed'}
New-Item -ItemType Directory -Force "$out/engine" | Out-Null
Copy-Item dist/switch-core/* "$out/engine" -Recurse -Force
$lib="$wv/lib/net462/Microsoft.Web.WebView2"
Copy-Item "$lib.Core.dll","$lib.WinForms.dll","$wv/runtimes/win-x64/native/WebView2Loader.dll","$wv/LICENSE.txt","$wv/NOTICE.txt" $out
& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:winexe /platform:x64 /win32manifest:desktop\app.manifest /win32icon:desktop\app.ico "/out:$out/Agent Switch.exe" "/reference:$lib.Core.dll" "/reference:$lib.WinForms.dll" desktop\Window.cs
if($LASTEXITCODE){throw 'Window build failed'}
Copy-Item -LiteralPath "$PSScriptRoot/../LICENSE" -Destination "$out/Agent-Switch-LICENSE.txt" -Force
Compress-Archive -LiteralPath $out -DestinationPath dist/Agent-Switch-Windows-x64.zip -Force
