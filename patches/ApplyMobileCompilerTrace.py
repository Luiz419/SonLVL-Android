#!/usr/bin/env python3
"""Inject persistent breadcrumbs into the Android ROM build flow."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8")
start = s.index("    private async Task BuildRom()")
end = s.index("    private static async Task WriteWithBackup(", start)
method = s[start:end]

if "Action<string> TraceBuildStep" in method:
    print("Rastreamento de etapas já aplicado.")
    raise SystemExit(0)

opening = "    private async Task BuildRom()\n    {\n"
trace = r'''        Action<string> TraceBuildStep = stage =>
        {
            string line = DateTime.Now.ToString("O") + " | " + stage + Environment.NewLine;
            try
            {
                string internalLog = Path.Combine(FileSystem.AppDataDirectory, "rom-build-trace.log");
                File.AppendAllText(internalLog, line);
            }
            catch { }
            try
            {
                string externalLog = "/storage/emulated/0/SonLVL-Android/data/rom-build-trace.log";
                Directory.CreateDirectory(Path.GetDirectoryName(externalLog)!);
                File.AppendAllText(externalLog, line);
            }
            catch { }
        };
        TraceBuildStep("00 - BuildRom entered");
'''
if method.count(opening) != 1:
    raise SystemExit("Abertura esperada de BuildRom não encontrada")
method = method.replace(opening, opening + trace, 1)

steps = [
    ("        if (_isBuildingRom)\n", "01 - duplicate tap guard"),
    ("        _isBuildingRom = true;\n", "02 - lock acquired"),
    ("        if (_loadedProject is null)\n", "03 - loaded project check"),
    ("            if (Unsaved) await SaveProjectChanges();\n", "04 - save project changes"),
    ("            var picked = await FilePicker.Default.PickAsync(new PickOptions\n", "05 - opening ZIP picker"),
    ("            Directory.CreateDirectory(sharedRoot);\n", "06 - creating shared data folder"),
    ("            using (var input = await picked.OpenReadAsync())\n", "07 - opening selected ZIP stream"),
    ("            var candidates = shellScripts.Concat(luaScripts).OrderBy(p => p.Path, StringComparer.OrdinalIgnoreCase).ToArray();\n", "08 - locating build entrypoints"),
    ("            string? choice = candidates.Length == 1 ? Path.GetRelativePath(destination, candidates[0].Path) :\n", "09 - selecting entrypoint"),
    ("            bool confirm = await DisplayAlert(\"Compilar localmente\",\n", "10 - showing compile confirmation"),
    ("            script = Path.GetFullPath(script);\n", "11 - validating script path"),
    ("            if (runtime == \"lua\")\n", "12 - Lua runtime branch"),
    ("                    using var lua = new Lua();\n", "13 - constructing NLua runtime"),
    ("                    lua.DoFile(script);\n", "14 - executing Lua script"),
    ("            var startInfo = new ProcessStartInfo\n", "15 - preparing shell process"),
    ("            using var process = new Process { StartInfo = startInfo };\n", "16 - constructing shell process"),
    ("            if (!process.Start())\n", "17 - starting shell process"),
]
for needle, label in steps:
    if needle in method:
        method = method.replace(needle, f'        TraceBuildStep("{label}");\n' + needle, 1)
    else:
        print("Aviso: etapa não localizada:", label)

s = s[:start] + method + s[end:]
main.write_text(s, encoding="utf-8")
print("Rastreamento persistente adicionado; log interno rom-build-trace.log e externo rom-build-trace.log.")
