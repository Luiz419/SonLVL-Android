from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8")

# A Func<Task> handler can propagate a fault through the button's async event
# callback. Give the ROM action an explicit outer safety boundary as well.
if "private async Task BuildRomSafe()" not in s:
    marker = "    private async Task BuildRom()"
    if s.count(marker) != 1:
        raise SystemExit(f"BuildRom esperado uma vez; encontrado {s.count(marker)}")
    wrapper = """    private async Task BuildRomSafe()
    {
        try
        {
            await BuildRom();
        }
        catch (Exception ex)
        {
            string diagnostic = ex.ToString();
            try
            {
                string logPath = Path.Combine(FileSystem.AppDataDirectory, "rom-build-crash.log");
                await File.AppendAllTextAsync(logPath,
                    DateTime.Now.ToString("O") + " [BuildRomSafe]\\n" + diagnostic + "\\n\\n");
            }
            catch { }

            try
            {
                await MainThread.InvokeOnMainThreadAsync(async () =>
                    await DisplayAlert("Falha ao iniciar compilação", ex.Message, "OK"));
            }
            catch { }
        }
    }

"""
    s = s.replace(marker, wrapper + marker, 1)

s = s.replace('MakeButton("Compilar no telefone", BuildRom)', 'MakeButton("Compilar no telefone", BuildRomSafe)')
s = s.replace('MakeButton("Compilar ROM", BuildRom)', 'MakeButton("Compilar ROM", BuildRomSafe)')
s = s.replace('MakeButton("Compilar no PC", BuildRom)', 'MakeButton("Compilar no PC", BuildRomSafe)')

if "MakeButton(\"Compilar no telefone\", BuildRomSafe)" not in s:
    raise SystemExit("Botão de compilação não foi conectado ao wrapper seguro")

main.write_text(s, encoding="utf-8")
print("Handler de compilação protegido por wrapper assíncrono com registro de exceções.")
