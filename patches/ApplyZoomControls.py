"""Add explicit zoom controls and fit-to-view for touch-first editing."""
from pathlib import Path

root = Path("source/SonLVL-Android-Port")
if not root.exists():
    raise SystemExit("Pasta extraida do SonLVL nao encontrada")
main = root / "SonLVL.Mobile/MainPage.cs"
text = main.read_text(encoding="utf-8")

anchor = '        modes.Add(MakeButton("Grade", ToggleLayoutGrid));\n'
if 'MakeButton("Zoom +", ZoomIn)' not in text:
    if anchor not in text:
        raise SystemExit("Barra de ferramentas do editor não encontrada (Grade)")
    text = text.replace(anchor, anchor +
        '        modes.Add(MakeButton("Zoom +", ZoomIn));\n'
        '        modes.Add(MakeButton("Zoom −", ZoomOut));\n'
        '        modes.Add(MakeButton("100%", ZoomActual));\n'
        '        modes.Add(MakeButton("Ajustar", FitCanvas));\n', 1)

method_anchor = '    private async Task ShowGuide()\n'
methods = """    private Task ZoomIn() => ChangeZoom(1.25);
    private Task ZoomOut() => ChangeZoom(0.8);

    private Task ZoomActual()
    {
        SetZoomAroundCenter(1.0);
        return Task.CompletedTask;
    }

    private Task ChangeZoom(double factor)
    {
        SetZoomAroundCenter(_workspace.Zoom * factor);
        return Task.CompletedTask;
    }

    private void SetZoomAroundCenter(double requestedZoom)
    {
        double oldZoom = _workspace.Zoom;
        double newZoom = Math.Clamp(requestedZoom, 0.25, 8.0);
        if (Math.Abs(newZoom - oldZoom) < 0.0001) return;

        double centerX = Math.Max(0, _canvas.Width) / 2.0;
        double centerY = Math.Max(0, _canvas.Height) / 2.0;
        double worldX = (centerX - _workspace.PanX) / oldZoom;
        double worldY = (centerY - _workspace.PanY) / oldZoom;
        _workspace.SetZoom(newZoom);
        _workspace.Pan(centerX - worldX * newZoom - _workspace.PanX,
                       centerY - worldY * newZoom - _workspace.PanY);
        _canvas.Invalidate();
    }

    private Task FitCanvas()
    {
        double worldWidth = 0, worldHeight = 0;
        if (_workspace.Mode is EditorMode.Level or EditorMode.Objects or EditorMode.Foreground or EditorMode.Background)
        {
            if (_workspace.Layout is { } layout)
            {
                worldWidth = layout.Foreground.GetLength(0) * 24.0;
                worldHeight = layout.Foreground.GetLength(1) * 24.0;
            }
        }
        else if (_workspace.Mode == EditorMode.Art && _workspace.ArtPixels is { } art)
        {
            worldWidth = art.GetLength(0) * 2.0;
            worldHeight = art.GetLength(1) * 2.0;
        }
        else if (_workspace.Mode == EditorMode.Chunks && _workspace.Chunks.Count > 0)
        {
            worldWidth = 128; worldHeight = 128;
        }
        else if (_workspace.Mode == EditorMode.Blocks && _workspace.Blocks.Count > 0)
        {
            worldWidth = 16; worldHeight = 16;
        }
        else if (_workspace.Mode == EditorMode.Tiles)
        {
            worldWidth = 8; worldHeight = 8;
        }

        if (worldWidth <= 0 || worldHeight <= 0 || _canvas.Width <= 0 || _canvas.Height <= 0)
        {
            SetZoomAroundCenter(1.0);
            return Task.CompletedTask;
        }

        double fit = Math.Clamp(Math.Min(_canvas.Width / worldWidth, _canvas.Height / worldHeight) * 0.92, 0.25, 8.0);
        _workspace.SetZoom(fit);
        _workspace.Pan((_canvas.Width - worldWidth * fit) / 2.0 - _workspace.PanX,
                       (_canvas.Height - worldHeight * fit) / 2.0 - _workspace.PanY);
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

"""
if 'private Task ZoomIn()' not in text:
    if method_anchor not in text:
        raise SystemExit("Ponto de inserção dos métodos de zoom não encontrado")
    text = text.replace(method_anchor, methods + method_anchor, 1)

text = text.replace(
    'Gestos: arrastar = mover • pinça = zoom',
    'Zoom: botões +/−, 100% e Ajustar • Gestos: arrastar = mover • pinça = zoom'
)
main.write_text(text, encoding="utf-8")

# Stamp the app package as v0.8.0 (Android versionCode 16 follows v0.7.1's 15).
projects = list(root.glob("SonLVL.Mobile/*.csproj"))
if not projects:
    raise SystemExit("Projeto MAUI não encontrado para atualizar a versão")
project = projects[0]
csproj = project.read_text(encoding="utf-8")
import re
csproj, display_count = re.subn(
    r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>",
    "<ApplicationDisplayVersion>0.8.0</ApplicationDisplayVersion>", csproj, count=1)
csproj, code_count = re.subn(
    r"<ApplicationVersion>\\d+</ApplicationVersion>",
    "<ApplicationVersion>16</ApplicationVersion>", csproj, count=1)
if display_count != 1 or code_count != 1:
    raise SystemExit("Não foi possível atualizar a versão do APK para 0.8.0")
project.write_text(csproj, encoding="utf-8")
print("Controles de zoom e ajuste à tela aplicados; versão do app 0.8.0 (code 16).")
