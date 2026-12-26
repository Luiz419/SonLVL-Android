#!/usr/bin/env python3
"""Adds a local compiler runner screen to the Android app after existing patches."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8")

if "using System.Diagnostics;" not in s:
    idx = s.find("namespace ")
    if idx < 0:
        raise SystemExit("namespace MainPage não encontrado")
    s = s[:idx] + "using System.Diagnostics;\n\n" + s[idx:]

start = s.index("    private async Task BuildRom()")
end = s.index("    private static async Task WriteWithBackup(", start)
method = r'''    private async Task BuildRom()
    {
        if (_loadedProject is null)
        {
            await DisplayAlert("Compilar no telefone", "Abra primeiro um projeto/decomp.", "OK");
            return;
        }

        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;

            var chosen = await FilePicker.Default.PickAsync(new PickOptions
            {
                PickerTitle = "Selecione o assembler/compilador executável da decomp"
            });
            if (chosen is null) return;

            string executable = chosen.FullPath;
            string args = await DisplayPromptAsync(
                "Argumentos de compilação",
                "Informe os argumentos que o compilador da decomp espera. Deixe vazio se não precisar.",
                "Executar", "Cancelar", placeholder: "ex.: -v",
                initialValue: "");
            if (args is null) return;

            bool confirm = await DisplayAlert(
                "Compilação local",
                $"Executável: {Path.GetFileName(executable)}\nArgumentos: {args}\n\nO processo será executado no Android. Alguns compiladores de PC (x86/x64 ou scripts .bat/.sh) não são compatíveis com Android.",
                "Compilar", "Cancelar");
            if (!confirm) return;

            var startInfo = new ProcessStartInfo
            {
                FileName = executable,
                Arguments = args,
                WorkingDirectory = Path.GetDirectoryName(executable) ?? FileSystem.AppDataDirectory,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true
            };
            using var process = new Process { StartInfo = startInfo };
            if (!process.Start())
                throw new InvalidOperationException("O Android não conseguiu iniciar o executável selecionado.");

            Task<string> stdout = process.StandardOutput.ReadToEndAsync();
            Task<string> stderr = process.StandardError.ReadToEndAsync();
            await process.WaitForExitAsync();
            string log = (await stdout) + "\n" + (await stderr);
            if (string.IsNullOrWhiteSpace(log)) log = "(O compilador não produziu saída.)";
            if (log.Length > 12000) log = log[^12000..];

            await DisplayAlert(
                process.ExitCode == 0 ? "Compilação finalizada" : "Compilação falhou",
                $"Código de saída: {process.ExitCode}\n\n{log}",
                "OK");
        }
        catch (Exception ex)
        {
            await DisplayAlert("Erro na compilação local", ex.Message, "OK");
        }
    }

'''
s = s[:start] + method + s[end:]
s = s.replace('MakeButton("Compilar no PC", BuildRom)', 'MakeButton("Compilar no telefone", BuildRom)')
s = s.replace('MakeButton("Compilar ROM", BuildRom)', 'MakeButton("Compilar no telefone", BuildRom)')
main.write_text(s, encoding="utf-8")
print("Runner de compilação local aplicado.")
