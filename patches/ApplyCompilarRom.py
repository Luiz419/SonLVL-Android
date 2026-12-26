# Evita executar o assembler ASL externo no Android. Compartilha o projeto para compilação no PC.
from pathlib import Path
root = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent
main = root / "MainPage.cs"
s = main.read_text(encoding="utf-8-sig")
a = s.index("    private async Task BuildRom()")
b = s.index("    private static async Task WriteWithBackup(", a)
method = """    private async Task BuildRom()
    {
        if (_loadedProject is null)
        {
            await DisplayAlert("Compilar no PC", "Abra a pasta da decompilação primeiro.", "OK");
            return;
        }
        try
        {
            if (Unsaved) await SaveProjectChanges();
            if (Unsaved) return;
            await DisplayAlert("Compilar no PC", "A compilação da ROM será feita no computador. O projeto será compartilhado; o aplicativo Android não executará o ASL.", "OK");
            await ShareProject();
        }
        catch (Exception ex) { await DisplayAlert("Compilar no PC", ex.Message, "OK"); }
    }

"""
s = s[:a] + method + s[b:]
s = s.replace('MakeButton("Compilar ROM", BuildRom)', 'MakeButton("Compilar no PC", BuildRom)')
main.write_text(s, encoding="utf-8")
print("BuildRom no Android substituído por compartilhamento do projeto.")
