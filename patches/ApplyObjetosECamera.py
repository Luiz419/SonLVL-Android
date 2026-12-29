#!/usr/bin/env python3
"""Correção completa de salvamento de objetos na ROM, câmera livre e painel de variantes."""
from pathlib import Path
import re

root = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent

# ==============================================================================
# 1. MAINPAGE.CS: Ordenar objetos por X antes de salvar/compilar + Câmera Livre
# ==============================================================================
main_path = root / "MainPage.cs"
main_code = main_path.read_text(encoding="utf-8-sig")

# Injeta ordenação por X e salvamento garantido logo no início do BuildRom()
target_build = "            if (Unsaved) await SaveProjectChanges();"
replacement_build = """            // Ordena objetos por coordenada X (exigência do ObjPosLoad do Mega Drive)
            if (_workspace.Objects.Count > 1)
            {
                _workspace.SortObjectsForRom();
            }
            if (Unsaved) await SaveProjectChanges();"""

if target_build in main_code and "SortObjectsForRom()" not in main_code:
    main_code = main_code.replace(target_build, replacement_build, 1)

# Adiciona botão "Câmera Livre" na aba Fase
target_tabs = '        bar.Add(MakeButton("Enviar ZIP", ShareProject));'
replacement_tabs = '''        bar.Add(MakeButton("Enviar ZIP", ShareProject));
        bar.Add(MakeButton("Câmera: Livre", ToggleFreeCamera));'''

if target_tabs in main_code and "ToggleFreeCamera" not in main_code:
    main_code = main_code.replace(target_tabs, replacement_tabs, 1)

# Adiciona o método ToggleFreeCamera e helper de bounds expandidos
helper_methods = '''
    private bool _freeCameraEnabled = true;

    private Task ToggleFreeCamera(object? sender, EventArgs e)
    {
        _freeCameraEnabled = !_freeCameraEnabled;
        _workspace.FreeCameraBounds = _freeCameraEnabled;
        if (sender is Button btn)
            btn.Text = _freeCameraEnabled ? "Câmera: Livre" : "Câmera: Travada";
        _modeLabel.Text = _freeCameraEnabled
            ? "Câmera liberada para todo o layout expandido"
            : "Câmera limitada às bordas da fase";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }
'''

# Compatibilidade caso MakeButton aceite Func<Task> sem parâmetros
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
    # Verifica assinatura de MakeButton no MainPage.cs
    if "MakeButton(string text, Func<Task>" in main_code or "MakeButton(\"Criar save\", CreateSave)" in main_code:
        main_code = main_code.replace("    private async Task CreateSave()", helper_methods_noparam + "\n    private async Task CreateSave()", 1)
    else:
        main_code = main_code.replace("    private async Task CreateSave()", helper_methods + "\n    private async Task CreateSave()", 1)

main_path.write_text(main_code, encoding="utf-8")

# ==============================================================================
# 2. EDITORWORKSPACE.EDITING.CS: Ordenação por X e Liberação de Limites (Pan)
# ==============================================================================
ws_edit_path = root / "Editor" / "EditorWorkspace.Editing.cs"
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
            // Libera 2048px extras além do fim do mapa para permitir edição livre
            return (Math.Max(maxW, 4096) + 2048, Math.Max(maxH, 2048) + 2048);
        }
        return (Math.Max(320, maxW), Math.Max(224, maxH));
    }
'''

if "SortObjectsForRom()" not in ws_edit_code:
    last_brace = ws_edit_code.rfind("}")
    ws_edit_code = ws_edit_code[:last_brace] + sort_and_bounds + "\n}\n"
    ws_edit_path.write_text(ws_edit_code, encoding="utf-8")

# Remove travas antigas de PanX / PanY no EditorWorkspace.cs principal (se existir)
ws_main_path = root / "Editor" / "EditorWorkspace.cs"
if ws_main_path.exists():
    ws_main_code = ws_main_path.read_text(encoding="utf-8-sig")
    # Substitui clamps fixos em PanX/PanY usando GetExpandedWorldBounds()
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
# 3. OBJECTPANELS.CS: Seletor Rápido de Variantes (SubTypes) no Painel Lateral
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

print("ApplyObjetosECamera.py aplicado com sucesso!")
