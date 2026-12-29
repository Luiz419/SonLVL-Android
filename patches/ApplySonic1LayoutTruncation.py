#!/usr/bin/env python3
"""Make Sonic 1 truncated layout resources load safely + Object ROM save, Free Camera & Subtypes."""
from pathlib import Path
import re

# ==============================================================================
# PARTE 1: Correção original do Layout Truncado do Sonic 1
# ==============================================================================
matches = [
    p for p in Path("source").rglob("LayoutCodec.cs")
    if p.parent.name == "Formats" and p.parent.parent.name == "SonLVL.Core"
]
if len(matches) != 1:
    raise SystemExit(f"Expected one SonLVL.Core/Formats/LayoutCodec.cs; found {len(matches)}")

path = matches[0]
text = path.read_text(encoding="utf-8-sig")
marker = "private static (ushort[,] Tiles, bool[,] Loop) ReadS1Plane(byte[] raw)"
start = text.find(marker)
if start < 0:
    raise SystemExit("ReadS1Plane(byte[] raw) not found")

open_brace = text.find("{", start)
if open_brace < 0:
    raise SystemExit("ReadS1Plane opening brace not found")
depth = 0
end = -1
for i in range(open_brace, len(text)):
    if text[i] == "{":
        depth += 1
    elif text[i] == "}":
        depth -= 1
        if depth == 0:
            end = i + 1
            break
if end < 0:
    raise SystemExit("ReadS1Plane closing brace not found")

current = text[start:end]
if "int available = Math.Max(0, Math.Min(width * height, raw.Length - 2));" in current:
    if "for (int index = 0; index < available; index++)" not in current:
        raise SystemExit("ReadS1Plane has inconsistent partial-data handling")
    print("Sonic 1 layout zero-fill handling is already present; verified.")
else:
    replacement = '''private static (ushort[,] Tiles, bool[,] Loop) ReadS1Plane(byte[] raw)
    {
        if (raw.Length < 2) throw new InvalidDataException("Layout Sonic 1 inválido: cabeçalho incompleto.");
        int width = raw[0] + 1, height = raw[1] + 1;
        if (width > 64 || height > 8 || (long)width * height > 512)
            throw new InvalidDataException("Dimensões Sonic 1 fora do limite.");
        var tiles = new ushort[width, height];
        var loop = new bool[width, height];
        int available = Math.Max(0, Math.Min(width * height, raw.Length - 2));
        int p = 2;
        for (int index = 0; index < available; index++)
        {
            int x = index % width, y = index / width;
            byte value = raw[p++];
            tiles[x, y] = (ushort)(value & 0x7F);
            loop[x, y] = (value & 0x80) != 0;
        }
        return (tiles, loop);
    }'''
    text = text[:start] + replacement + text[end:]
    path.write_text(text, encoding="utf-8")
    print(f"Applied Sonic 1 truncated-layout zero-fill fix: {path}")

# ==============================================================================
# PARTE 2: Salvamento de Objetos na ROM (Ordenado por X) + Câmera Livre
# ==============================================================================
root = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent

main_path = root / "MainPage.cs"
main_code = main_path.read_text(encoding="utf-8-sig")

target_build = "            if (Unsaved) await SaveProjectChanges();"
replacement_build = """            // Ordena objetos por coordenada X (exigência do ObjPosLoad do Mega Drive)
            if (_workspace.Objects.Count > 1)
            {
                _workspace.SortObjectsForRom();
            }
            if (Unsaved) await SaveProjectChanges();"""

if target_build in main_code and "SortObjectsForRom()" not in main_code:
    main_code = main_code.replace(target_build, replacement_build, 1)

target_tabs = '        bar.Add(MakeButton("Enviar ZIP", ShareProject));'
replacement_tabs = '''        bar.Add(MakeButton("Enviar ZIP", ShareProject));
        bar.Add(MakeButton("Câmera: Livre", ToggleFreeCamera));'''

if target_tabs in main_code and "ToggleFreeCamera" not in main_code:
    main_code = main_code.replace(target_tabs, replacement_tabs, 1)

helper_methods_noparam = '''
    private bool _freeCameraEnabled = true;

    private Task ToggleFreeCamera()
    {
        _freeCameraEnabled = !_freeCameraEnabled;
        _workspace.FreeCameraBounds = _freeCameraEnabled;
        _modeLabel.Text = _freeCameraEnabled
            ? "Câmera: Livre (sem trava de bordas)"
            : "Câmera: Travada nos limites da fase";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }
'''

if "private Task ToggleFreeCamera" not in main_code:
    main_code = main_code.replace(
        "    private async Task CreateSave()",
        helper_methods_noparam + "\n    private async Task CreateSave()",
        1
    )

main_path.write_text(main_code, encoding="utf-8")

# ==============================================================================
# PARTE 3: EditorWorkspace (Ordenação por X e Limites Expandidos)
# ==============================================================================
ws_edit_path = root / "Editor" / "EditorWorkspace.Editing.cs"
ws_edit_code = ws_edit_path.read_text(encoding="utf-8-sig")
# Localiza EditorWorkspace.Editing.cs em qualquer subpasta
ws_edit_matches = list(root.rglob("EditorWorkspace.Editing.cs"))

if len(ws_edit_matches) > 1:
    raise SystemExit(
        "Mais de um EditorWorkspace.Editing.cs encontrado: "
        + ", ".join(str(p) for p in ws_edit_matches)
    )

if ws_edit_matches:
    ws_edit_path = ws_edit_matches[0]
else:
    # Fallback para EditorWorkspace.cs
    ws_edit_path = root / "Editor" / "EditorWorkspace.cs"

    if not ws_edit_path.exists():
        raise SystemExit(
            "EditorWorkspace.Editing.cs e EditorWorkspace.cs "
            "não foram encontrados."
        )

    print(
        "EditorWorkspace.Editing.cs não encontrado. "
        "Usando EditorWorkspace.cs como fallback."
    )

ws_edit_code = ws_edit_path.read_text(encoding="utf-8-sig")
sort_and_bounds = '''
    public bool FreeCameraBounds { get; set; } = true;

    /// <summary>Ordena os objetos por X crescente para o motor do Mega Drive carregar todos na ROM.</summary>
    public void SortObjectsForRom()
    {
        if (_objects.Count <= 1) return;
        var sorted = _objects.OrderBy(o => o.X).ThenBy(o => o.Y).ToList();
        _objects.Clear();
        _objects.AddRange(sorted);
        ObjectDataDirty = true;
    }

    /// <summary>Calcula a largura/altura máxima dinâmica considerando chunks extras adicionados.</summary>
    public (int WidthPx, int HeightPx) GetExpandedWorldBounds()
    {
        int chunkPx = ObjectLayoutFormat == "S1" ? 256 : 128;
        int layoutW = Layout is not null ? Layout.Foreground.GetLength(0) * chunkPx : 0;
        int layoutH = Layout is not null ? Layout.Foreground.GetLength(1) * chunkPx : 0;
        int sceneW = ScenePixels?.GetLength(0) ?? 0;
        int sceneH = ScenePixels?.GetLength(1) ?? 0;

        int maxW = Math.Max(layoutW, sceneW);
        int maxH = Math.Max(layoutH, sceneH);

        if (FreeCameraBounds)
        {
            return (Math.Max(maxW, 4096) + 2048, Math.Max(maxH, 2048) + 2048);
        }
        return (Math.Max(320, maxW), Math.Max(224, maxH));
    }
'''

if "SortObjectsForRom()" not in ws_edit_code:
    last_brace = ws_edit_code.rfind("}")
    ws_edit_code = ws_edit_code[:last_brace] + sort_and_bounds + "\n}\n"
    ws_edit_path.write_text(ws_edit_code, encoding="utf-8")

ws_main_path = root / "Editor" / "EditorWorkspace.cs"
if ws_main_path.exists():
    ws_main_code = ws_main_path.read_text(encoding="utf-8-sig")
    ws_main_code = re.sub(
        r"Math\.Clamp\(PanX,\s*0,\s*[^)]+\)",
        "Math.Clamp(PanX, FreeCameraBounds ? -512 : 0, GetExpandedWorldBounds().WidthPx)",
        ws_main_code
    )
    ws_main_code = re.sub(
        r"Math\.Clamp\(PanY,\s*0,\s*[^)]+\)",
        "Math.Clamp(PanY, FreeCameraBounds ? -512 : 0, GetExpandedWorldBounds().HeightPx)",
        ws_main_code
    )
    ws_main_path.write_text(ws_main_code, encoding="utf-8")

# ==============================================================================
# PARTE 4: Barra Rápida de Variantes (SubTypes) no Painel de Objetos
# ==============================================================================
panels_path = root / "Editor" / "ObjectPanels.cs"
if panels_path.exists():
    panels_code = panels_path.read_text(encoding="utf-8-sig")
    if "_subtypeQuickBar" not in panels_code:
        panels_code = panels_code.replace(
            '        _body.Children.Add(grid);',
            '''        _body.Children.Add(grid);
        _body.Children.Add(new Label
        {
            Text = "VARIANTES RÁPIDAS (SUBTYPE)",
            FontSize = 10,
            FontAttributes = FontAttributes.Bold,
            TextColor = Color.FromArgb("#AAB6C6"),
            Margin = new Thickness(0, 6, 0, 0)
        });
        var _subtypeQuickBar = new FlexLayout { Wrap = Microsoft.Maui.Layouts.FlexWrap.Wrap };
        for (byte st = 0; st <= 0x0F; st++)
        {
            byte val = st;
            var btn = new Button
            {
                Text = val.ToString("X2"),
                FontSize = 10,
                Padding = new Thickness(6, 2),
                Margin = new Thickness(2),
                HeightRequest = 28,
                MinimumWidthRequest = 34,
                BackgroundColor = Color.FromArgb("#242E3F"),
                TextColor = Colors.White
            };
            btn.Clicked += (_, _) =>
            {
                _subtypeEntry.Text = val.ToString("X2");
                Apply();
            };
            _subtypeQuickBar.Children.Add(btn);
        }
        _body.Children.Add(_subtypeQuickBar);''',
            1
        )
        panels_path.write_text(panels_code, encoding="utf-8")

print("ApplySonic1LayoutTruncation + Objetos/Câmera/Variantes aplicados com sucesso!")
