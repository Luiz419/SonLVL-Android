#!/usr/bin/env python3
"""Adds shared-storage data folder and Android shell build runner."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8")

# NLua embeds the Lua 5.4 runtime into the Android app; no external "lua"
# executable or PATH lookup is needed for .lua entrypoints.
project = main.parent / "SonLVL.Mobile.csproj"
project_text = project.read_text(encoding="utf-8")
package_ref = '<PackageReference Include="NLua" Version="1.7.9" />'
if package_ref not in project_text:
    project_text = project_text.replace("</Project>", "  <ItemGroup>\n    " + package_ref + "\n  </ItemGroup>\n</Project>")
    project.write_text(project_text, encoding="utf-8")
    print("NLua 1.7.9 adicionado ao projeto MAUI para runtime Lua embutido.")
else:
    print("NLua já está referenciado no projeto MAUI.")

for using in ("using System.Diagnostics;", "using System.IO.Compression;", "using NLua;"):
    if using not in s:
        idx = s.find("namespace ")
        if idx < 0:
            raise SystemExit("namespace MainPage não encontrado")
        s = s[:idx] + using + "\n" + s[idx:]

# Prevent duplicate taps from launching overlapping ZIP extraction / Lua executions.
if "_isBuildingRom" not in s:
    marker_field = "    private async Task BuildRom()"
    s = s.replace(marker_field, "    private bool _isBuildingRom = false;\n\n" + marker_field, 1)

start = s.index("    private async Task BuildRom()")
end = s.index("    private static async Task WriteWithBackup(", start)
method = r'''    private async Task BuildRom()
    {
        if (_isBuildingRom)
        {
            await DisplayAlert("Compilação em andamento", "Já existe uma compilação sendo preparada ou executada. Aguarde terminar.", "OK");
            return;
        }
        _isBuildingRom = true;
        if (_loadedProject is null)
        {
            _isBuildingRom = false;
            await DisplayAlert("Compilar no telefone", "Abra primeiro um projeto/decomp.", "OK");
            return;
        }

        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;

            var picked = await FilePicker.Default.PickAsync(new PickOptions
            {
                PickerTitle = "Selecione o ZIP da decompilação (S1/S2/S3K)"
            });
            if (picked is null) return;
            if (!picked.FileName.EndsWith(".zip", StringComparison.OrdinalIgnoreCase))
            {
                await DisplayAlert("Arquivo inválido", "Selecione um arquivo ZIP da decomp. O ZIP não é um executável.", "OK");
                return;
            }

            // Shared internal storage requested: /storage/emulated/0/SonLVL-Android/data.
#if ANDROID
            if (Android.OS.Build.VERSION.SdkInt >= Android.OS.BuildVersionCodes.R
                && !Android.OS.Environment.IsExternalStorageManager)
            {
                await DisplayAlert("Permissão de armazenamento",
                    "Para criar e usar a pasta data em /storage/emulated/0/SonLVL-Android/data, habilite 'Permitir gerenciamento de todos os arquivos' para SonLVL Mobile na próxima tela. Depois volte ao app e toque em Compilar novamente.", "Abrir configurações");
                var settingsIntent = new Android.Content.Intent(Android.Provider.Settings.ActionManageAppAllFilesAccessPermission,
                    Android.Net.Uri.Parse("package:" + Android.App.Application.Context.PackageName));
                settingsIntent.AddFlags(Android.Content.ActivityFlags.NewTask);
                Android.App.Application.Context.StartActivity(settingsIntent);
                return;
            }
#endif
            string sharedRoot = "/storage/emulated/0/SonLVL-Android/data";
            Directory.CreateDirectory(sharedRoot);
            string projectName = Path.GetFileNameWithoutExtension(picked.FileName);
            foreach (char c in Path.GetInvalidFileNameChars()) projectName = projectName.Replace(c, '_');
            string destination = Path.Combine(sharedRoot, projectName);
            Directory.CreateDirectory(destination);

            using (var input = await picked.OpenReadAsync())
            using (var archive = new ZipArchive(input, ZipArchiveMode.Read))
            {
                string rootFull = Path.GetFullPath(destination) + Path.DirectorySeparatorChar;
                foreach (var entry in archive.Entries)
                {
                    if (string.IsNullOrEmpty(entry.Name)) continue;
                    string target = Path.GetFullPath(Path.Combine(destination, entry.FullName));
                    if (!target.StartsWith(rootFull, StringComparison.Ordinal))
                        throw new InvalidDataException("O ZIP contém um caminho de arquivo inseguro.");
                    Directory.CreateDirectory(Path.GetDirectoryName(target)!);
                    using var source = entry.Open();
                    using var output = File.Create(target);
                    await source.CopyToAsync(output);
                }
            }

            // Fix the upstream Lua OS/architecture detector for Android ARM64.
            // Its broad "^arm" pattern otherwise labels "aarch64" as "arm",
            // causing common.lua to look for build_tools/Android-arm instead of
            // the ZIP's build_tools/Android-aarch64 native tool bundle.
            string osDetector = Path.Combine(destination, "build_tools", "lua", "get_os_name.lua");
            if (File.Exists(osDetector))
            {
                string detectorText = await File.ReadAllTextAsync(osDetector);
                const string armPattern = "        ['^arm']            = 'arm',";
                const string arm64Pattern = "        ['^aarch64']       = 'aarch64',\n" + armPattern;
                if (detectorText.Contains(armPattern, StringComparison.Ordinal)
                    && !detectorText.Contains("['^aarch64']", StringComparison.Ordinal))
                {
                    detectorText = detectorText.Replace(armPattern, arm64Pattern, StringComparison.Ordinal);
                    await File.WriteAllTextAsync(osDetector, detectorText);
                }
            }

            // Recognize common shell entrypoints and the Lua entrypoints used by
            // Sonic disassemblies (S1/S2 build.lua; S3K buildS3Complete.lua).
            var shellScripts = Directory.GetFiles(destination, "*.sh", SearchOption.AllDirectories)
                .Where(p => Path.GetFileName(p).Equals("build.sh", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("compile.sh", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("buildrom.sh", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("make.sh", StringComparison.OrdinalIgnoreCase))
                .Select(p => (Path: p, Runtime: "sh"))
                .ToArray();
            var luaScripts = Directory.GetFiles(destination, "*.lua", SearchOption.AllDirectories)
                .Where(p => Path.GetFileName(p).Equals("build.lua", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("buildS3Complete.lua", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("buildS3K.lua", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("builds.lua", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("builds3.lua", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("builds3complete.lua", StringComparison.OrdinalIgnoreCase)
                    || Path.GetFileName(p).Equals("compile.lua", StringComparison.OrdinalIgnoreCase))
                // Keep the three S3/S&K variants visible in the picker; each one is a distinct profile.
                .OrderBy(p => Path.GetFileName(p).Equals("builds3complete.lua", StringComparison.OrdinalIgnoreCase) ? 0
                    : Path.GetFileName(p).Equals("builds3.lua", StringComparison.OrdinalIgnoreCase) ? 1
                    : Path.GetFileName(p).Equals("builds.lua", StringComparison.OrdinalIgnoreCase) ? 2 : 3)
                .Select(p => (Path: p, Runtime: "lua"))
                .ToArray();
            var candidates = shellScripts.Concat(luaScripts).OrderBy(p => p.Path, StringComparer.OrdinalIgnoreCase).ToArray();
            if (candidates.Length == 0)
            {
                await DisplayAlert("Script de compilação não encontrado",
                    "Extraí o ZIP em " + destination + ", mas não localizei os entrypoints suportados (build.sh/compile.sh ou build.lua/buildS3Complete.lua). O log da extração está disponível no diretório data.",
                    "OK");
                return;
            }

            string? choice = candidates.Length == 1 ? Path.GetRelativePath(destination, candidates[0].Path) :
                await DisplayActionSheet("Selecione o script de compilação", "Cancelar", null,
                    candidates.Select(p => Path.GetRelativePath(destination, p.Path)).ToArray());
            if (string.IsNullOrWhiteSpace(choice) || choice == "Cancelar") return;
            var selected = candidates.First(p => Path.GetRelativePath(destination, p.Path) == choice);
            string script = selected.Path;
            string runtime = selected.Runtime;
            string args = await DisplayPromptAsync("Argumentos opcionais",
                "Informe argumentos simples do script ou deixe vazio para usar os padrões.",
                "Executar", "Cancelar", placeholder: "ex.: -v", initialValue: "");
            if (args is null) return;

            bool confirm = await DisplayAlert("Compilar localmente",
                $"Decomp extraída em:\n{destination}\n\nScript:\n{Path.GetRelativePath(destination, script)}\nArgumentos: {args}\n\nScripts Lua serão executados pelo interpretador embutido no app; scripts shell usarão /system/bin/sh. A pasta data do projeto fica em /storage/emulated/0/SonLVL-Android/data.",
                "Compilar", "Cancelar");
            if (!confirm) return;

            // Normalize paths and verify the selected entrypoint before starting.
            // Some ZIPs contain an extra directory layer or use mixed separators.
            script = Path.GetFullPath(script);
            if (!File.Exists(script))
                throw new FileNotFoundException("O script selecionado não existe após a extração. Extraia novamente o ZIP e tente de novo.", script);

            // Scan the complete extracted ZIP tree. Resolve the repository root
            // by walking upward from the chosen Lua entrypoint until build_tools
            // is found; this supports ZIPs with a wrapper folder such as s2disasm-master/.
            string scriptDirectory = Path.GetDirectoryName(script) ?? Path.GetFullPath(destination);
            string workingDirectory = scriptDirectory;
            string? repositoryRoot = null;
            DirectoryInfo? probe = new DirectoryInfo(scriptDirectory);
            while (probe != null)
            {
                if (Directory.Exists(Path.Combine(probe.FullName, "build_tools")))
                {
                    repositoryRoot = probe.FullName;
                    break;
                }
                probe = probe.Parent;
            }

            if (repositoryRoot != null)
            {
                workingDirectory = repositoryRoot;
                Console.WriteLine("[LuaBuild] Raiz da decomp encontrada: " + repositoryRoot);
            }
            else if (!Directory.Exists(workingDirectory))
            {
                workingDirectory = Path.GetFullPath(destination);
                if (!Directory.Exists(workingDirectory))
                    throw new DirectoryNotFoundException("A pasta extraída da decomp não existe: " + workingDirectory);
            }

            if (runtime == "lua")
            {
                // Execute Lua in-process using NLua's bundled Android-compatible runtime.
                // This removes the dependency on a preinstalled executable named "lua".
                string luaLog;
                bool succeeded = true;
                var output = new StringWriter();
                TextWriter originalOut = Console.Out;
                TextWriter originalError = Console.Error;
                string originalDirectory = Directory.GetCurrentDirectory();
                try
                {
                    Directory.SetCurrentDirectory(workingDirectory);
                    Console.SetOut(output);
                    Console.SetError(output);

                    using var lua = new Lua();
                    lua.NewTable("arg");
                    LuaTable argTable = lua.GetTable("arg");
                    argTable[0] = script;
                    int argIndex = 1;
                    foreach (string arg in args.Split(' ', StringSplitOptions.RemoveEmptyEntries))
                        argTable[argIndex++] = arg;

                    lua.DoFile(script);
                }
                catch (Exception luaException)
                {
                    succeeded = false;
                    output.WriteLine(luaException.ToString());
                }
                finally
                {
                    Console.SetOut(originalOut);
                    Console.SetError(originalError);
                    Directory.SetCurrentDirectory(originalDirectory);
                }

                luaLog = output.ToString();
                if (string.IsNullOrWhiteSpace(luaLog))
                    luaLog = succeeded ? "(O script Lua terminou sem imprimir saída.)" : "(Lua falhou sem detalhes adicionais.)";
                if (luaLog.Length > 12000) luaLog = luaLog[^12000..];
                await DisplayAlert(succeeded ? "Script Lua finalizado" : "Compilação Lua falhou",
                    luaLog, "OK");
                return;
            }

            string executable = "/system/bin/sh";
            if (!File.Exists(executable))
                throw new FileNotFoundException("O shell do Android (/system/bin/sh) não está disponível.", executable);

            var startInfo = new ProcessStartInfo
            {
                FileName = executable,
                WorkingDirectory = workingDirectory,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true
            };
            startInfo.ArgumentList.Add(Path.GetRelativePath(workingDirectory, script));
            if (!string.IsNullOrWhiteSpace(args))
                foreach (string arg in args.Split(' ', StringSplitOptions.RemoveEmptyEntries))
                    startInfo.ArgumentList.Add(arg);

            using var process = new Process { StartInfo = startInfo };
            if (!process.Start())
                throw new InvalidOperationException("O Android não conseguiu iniciar /system/bin/sh.");
            Task<string> stdout = process.StandardOutput.ReadToEndAsync();
            Task<string> stderr = process.StandardError.ReadToEndAsync();
            await process.WaitForExitAsync();
            string log = (await stdout) + "\n" + (await stderr);
            if (string.IsNullOrWhiteSpace(log)) log = "(O script não produziu saída.)";
            if (log.Length > 12000) log = log[^12000..];
            await DisplayAlert(process.ExitCode == 0 ? "Compilação finalizada" : "Compilação falhou",
                $"Código de saída: {process.ExitCode}\n\n{log}", "OK");
        }
        catch (Exception ex)
        {
            string detail = ex.Message;
            try
            {
                string crashLog = Path.Combine(FileSystem.AppDataDirectory, "rom-build-crash.log");
                await File.WriteAllTextAsync(crashLog,
                    DateTime.Now.ToString("O") + Environment.NewLine + ex.ToString() + Environment.NewLine);
                detail += "\\n\\nDiagnóstico completo salvo em: " + crashLog;
            }
            catch { }
            if (ex is System.ComponentModel.Win32Exception || detail.Contains("No such file or directory", StringComparison.OrdinalIgnoreCase))
            {
                detail += "\\n\\nConfira se o diretório extraído existe e se o interpretador solicitado está instalado. Para scripts Lua, o interpretador NLua agora é embutido no aplicativo; se ocorrer outra falha, o log exibirá a etapa ou dependência restante do build.";
            }
            await DisplayAlert("Erro na compilação local", detail, "OK");
        }
        finally
        {
            _isBuildingRom = false;
        }
    }

'''
s = s[:start] + method + s[end:]
s = s.replace('MakeButton("Compilar no PC", BuildRom)', 'MakeButton("Compilar no telefone", BuildRom)')
s = s.replace('MakeButton("Compilar ROM", BuildRom)', 'MakeButton("Compilar no telefone", BuildRom)')
main.write_text(s, encoding="utf-8")
print("Runner de compilação local com pasta data compartilhada e execução de scripts sh aplicado.")
