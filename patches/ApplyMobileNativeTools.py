#!/usr/bin/env python3
"""Configure native disassembly tools for the Android in-process Lua build runner."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8")

# This patch runs after ApplyMobileCompilerRunner.py, so it edits the generated BuildRom method.
method_start = s.index("    private async Task BuildRom()")
method_end = s.index("    private static async Task WriteWithBackup(", method_start)
method = s[method_start:method_end]

anchor = "                string originalDirectory = Directory.GetCurrentDirectory();\n"
if "originalBuildToolsDir" not in method:
    if method.count(anchor) != 1:
        raise SystemExit("Não foi possível localizar o ponto de preparação do runtime Lua.")
    method = method.replace(anchor, anchor + """                string? originalBuildToolsDir = Environment.GetEnvironmentVariable("BUILD_TOOLS_DIR");
                string? originalAsMsgPath = Environment.GetEnvironmentVariable("AS_MSGPATH");
                string nativeToolsRoot = Path.Combine(FileSystem.AppDataDirectory, "rom-build-tools", projectName);
""", 1)

anchor = "                    Directory.SetCurrentDirectory(workingDirectory);\n"
setup = r'''                    // Copy the selected disassembly's native tool bundle from shared storage
                    // into app-private storage. This avoids trying to execute binaries directly
                    // from /storage/emulated/0, where Android applies a no-exec policy.
                    string sourceBuildTools = Path.Combine(destination, "build_tools");
                    if (!Directory.Exists(sourceBuildTools) ||
                        !Directory.Exists(Path.Combine(sourceBuildTools, "Android-aarch64")))
                    {
                        // Some archives wrap the repository in one or more top-level folders.
                        string? discoveredTools = Directory.GetDirectories(destination, "build_tools", SearchOption.AllDirectories)
                            .FirstOrDefault(candidate =>
                                Directory.Exists(Path.Combine(candidate, "Android-aarch64")));
                        if (discoveredTools != null)
                        {
                            sourceBuildTools = discoveredTools;
                            Console.WriteLine("[AndroidNativeTools] build_tools encontrada em: " + sourceBuildTools);
                        }
                        else
                        {
                            string found = string.Join(Environment.NewLine,
                                Directory.GetDirectories(destination, "build_tools", SearchOption.AllDirectories));
                            throw new DirectoryNotFoundException(
                                "Não encontrei build_tools contendo Android-aarch64 dentro do ZIP extraído em: " +
                                destination + (string.IsNullOrWhiteSpace(found) ? "" :
                                Environment.NewLine + "Pastas build_tools encontradas:" + Environment.NewLine + found));
                        }
                    }

                    Directory.CreateDirectory(nativeToolsRoot);
                    foreach (string sourceFile in Directory.GetFiles(sourceBuildTools, "*", SearchOption.AllDirectories))
                    {
                        string relative = Path.GetRelativePath(sourceBuildTools, sourceFile);
                        string targetFile = Path.Combine(nativeToolsRoot, relative);
                        Directory.CreateDirectory(Path.GetDirectoryName(targetFile)!);
                        File.Copy(sourceFile, targetFile, true);

#if ANDROID
                        // Native executables are extensionless in these disassemblies.
                        if (string.IsNullOrEmpty(Path.GetExtension(sourceFile)))
                        {
                            try
                            {
                                File.SetUnixFileMode(targetFile,
                                    UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute |
                                    UnixFileMode.GroupRead | UnixFileMode.GroupExecute |
                                    UnixFileMode.OtherRead | UnixFileMode.OtherExecute);
                            }
                            catch (Exception permissionException)
                            {
                                Console.WriteLine("[AndroidNativeTools] chmod failed for " + targetFile + ": " + permissionException);
                            }
                        }
#endif
                    }

                    string androidToolsDirectory = Path.Combine(nativeToolsRoot, "Android-aarch64");
                    if (!Directory.Exists(androidToolsDirectory))
                        throw new DirectoryNotFoundException("O ZIP não contém build_tools/Android-aarch64: " + androidToolsDirectory);

                    Environment.SetEnvironmentVariable("BUILD_TOOLS_DIR", nativeToolsRoot);
                    Environment.SetEnvironmentVariable("AS_MSGPATH", androidToolsDirectory);
                    Console.WriteLine("[AndroidNativeTools] BUILD_TOOLS_DIR=" + nativeToolsRoot);
                    Console.WriteLine("[AndroidNativeTools] AS_MSGPATH=" + androidToolsDirectory);
'''
if "Copy the selected disassembly's native tool bundle" not in method:
    if method.count(anchor) != 1:
        raise SystemExit("Não foi possível localizar o ponto de cópia das ferramentas nativas.")
    method = method.replace(anchor, setup + anchor, 1)

anchor = "                    using var lua = new Lua();\n"
trace = r'''                    using var lua = new Lua();
                    // Trace every os.execute call (assembler, p2bin, Saxman and converters)
                    // and its return tuple into the compilation output shown to the user.
                    lua.DoString(
                        "local originalExecute = os.execute\n" +
                        "os.execute = function(command)\n" +
                        " print('[NativeTool] command=' .. tostring(command))\n" +
                        " local a,b,c = originalExecute(command)\n" +
                        " print('[NativeTool] result=' .. tostring(a) .. '|' .. tostring(b) .. '|' .. tostring(c))\n" +
                        " return a,b,c\n" +
                        "end");
                    lua["SONLVL_MOBILE_ANDROID"] = true;
'''
if "local originalExecute = os.execute" not in method:
    if method.count(anchor) != 1:
        raise SystemExit("Não foi possível localizar a inicialização NLua.")
    method = method.replace(anchor, trace, 1)

anchor = "                    Directory.SetCurrentDirectory(originalDirectory);\n"
restore = r'''                    Environment.SetEnvironmentVariable("BUILD_TOOLS_DIR", originalBuildToolsDir);
                    Environment.SetEnvironmentVariable("AS_MSGPATH", originalAsMsgPath);
                    Directory.SetCurrentDirectory(originalDirectory);
'''
if "Environment.SetEnvironmentVariable(\"BUILD_TOOLS_DIR\", originalBuildToolsDir);" not in method:
    if method.count(anchor) != 1:
        raise SystemExit("Não foi possível localizar a restauração do ambiente após Lua.")
    method = method.replace(anchor, restore, 1)

s = s[:method_start] + method + s[method_end:]
main.write_text(s, encoding="utf-8")
print("Ferramentas nativas copiadas para armazenamento privado; BUILD_TOOLS_DIR/AS_MSGPATH configurados e os.execute instrumentado.")
