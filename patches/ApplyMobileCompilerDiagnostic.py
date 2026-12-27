#!/usr/bin/env python3
"""Adds a visible diagnostic checkpoint before starting ROM compilation."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
s = main.read_text(encoding="utf-8")

marker = "    private async Task BuildRomSafe()"
if s.count(marker) != 1:
    raise SystemExit(f"BuildRomSafe esperado uma vez; encontrado {s.count(marker)}")

# This checkpoint is deliberately before the compilation workflow. If Android
# terminates while displaying this alert, the fault is in the button/UI path;
# if it proceeds, we can narrow the issue to the build workflow.
old = """    private async Task BuildRomSafe()
    {
        try
        {
            await BuildRom();
"""
new = """    private async Task BuildRomSafe()
    {
        try
        {
            await MainThread.InvokeOnMainThreadAsync(async () =>
                await DisplayAlert("Diagnóstico — Compilar",
                    "O toque no botão Compilar foi recebido pelo aplicativo.\n\n" +
                    "Checkpoint 1/2: handler do botão acionado.\n" +
                    "Checkpoint 2/2: preparando a rotina de compilação.\n\n" +
                    "Se o aplicativo fechar depois desta mensagem, a falha está dentro da rotina de compilação; " +
                    "se fechar antes dela, está na interface/ligação do botão.",
                    "Continuar"));
            await BuildRom();
"""
if s.count(old) != 1:
    raise SystemExit("Estrutura esperada de BuildRomSafe não encontrada exatamente uma vez")
s = s.replace(old, new, 1)
main.write_text(s, encoding="utf-8")
print("Checkpoint visual de diagnóstico conectado antes de BuildRom.")
