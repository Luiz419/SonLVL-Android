using System.Globalization;
using Microsoft.Maui.Controls;
using SonLVL.Core.Formats;

namespace SonLVL.Mobile.Editor;

/// <summary>Left side list of object types. Tap one to "arm" it, then tap the map to place it.</summary>
internal sealed class ObjectPalettePanel : ContentView
{
    private readonly VerticalStackLayout _list = new() { Spacing = 4, Padding = new Thickness(6) };
    private readonly Dictionary<byte, VerticalStackLayout> _items = new();
    private byte? _armed;

    public event Action<byte?>? ObjectChosen;

    public ObjectPalettePanel()
    {
        BackgroundColor = Color.FromArgb("#141A24");
        Content = new ScrollView { Content = _list };
    }

    public void SetItems(IEnumerable<KeyValuePair<byte, string>> items)
    {
        _list.Children.Clear();
        _items.Clear();
        _armed = null;
        foreach (KeyValuePair<byte, string> item in items)
        {
            byte id = item.Key;
            var icon = new BoxView
            {
                WidthRequest = 36,
                HeightRequest = 36,
                CornerRadius = 6,
                HorizontalOptions = LayoutOptions.Center,
                Color = Color.FromRgb(70 + (id * 47 % 130), 65 + (id * 71 % 130), 75 + (id * 29 % 130))
            };
            var idLabel = new Label
            {
                Text = id.ToString("X2"),
                FontSize = 9,
                TextColor = Color.FromArgb("#7E8CA0"),
                HorizontalTextAlignment = TextAlignment.Center
            };
            var nameLabel = new Label
            {
                Text = item.Value,
                FontSize = 10,
                TextColor = Color.FromArgb("#D9E2EF"),
                HorizontalTextAlignment = TextAlignment.Center,
                MaxLines = 2,
                LineBreakMode = LineBreakMode.TailTruncation
            };
            var box = new VerticalStackLayout { Spacing = 2, Padding = new Thickness(4) };
            box.Children.Add(icon);
            box.Children.Add(idLabel);
            box.Children.Add(nameLabel);
            var tap = new TapGestureRecognizer();
            tap.Tapped += (_, _) => Choose(id);
            box.GestureRecognizers.Add(tap);
            _items[id] = box;
            _list.Children.Add(box);
        }
    }

    private void Choose(byte id)
    {
        _armed = _armed == id ? null : id;
        foreach (KeyValuePair<byte, VerticalStackLayout> pair in _items)
            pair.Value.BackgroundColor = _armed == pair.Key ? Color.FromArgb("#2E4A73") : Colors.Transparent;
        ObjectChosen?.Invoke(_armed);
    }
}

/// <summary>Right side property editor for the selected object.</summary>
internal sealed class ObjectPropertiesPanel : ContentView
{
    private readonly Label _empty;
    private readonly VerticalStackLayout _body;
    private readonly Label _name = new() { FontSize = 12, TextColor = Colors.White };
    private readonly Label _position = new() { FontSize = 12, TextColor = Colors.White };
    private readonly Label _longDistance = new() { FontSize = 12, TextColor = Colors.White };
    private readonly Label _remember = new() { FontSize = 12, TextColor = Colors.White };
    private readonly Entry _idEntry = new() { FontSize = 13, TextColor = Colors.White, MaxLength = 2, WidthRequest = 56 };
    private readonly Entry _subtypeEntry = new() { FontSize = 13, TextColor = Colors.White, MaxLength = 2, WidthRequest = 56 };
    private readonly Switch _xFlip = new();
    private readonly Switch _yFlip = new();
    private bool _updating;
    private LevelObject? _current;
    private string _currentName = "";

    /// <summary>Raised with (id, subtype, xFlip, yFlip) when the user changes a field.</summary>
    public event Action<byte, byte, bool, bool>? ApplyRequested;

    public ObjectPropertiesPanel()
    {
        BackgroundColor = Color.FromArgb("#141A24");
        _empty = new Label
        {
            Text = "Selecione um objeto no mapa (modo Objetos) para ver e editar as propriedades.",
            FontSize = 12,
            TextColor = Color.FromArgb("#8291A5"),
            Margin = new Thickness(10)
        };

        var grid = new Grid
        {
            ColumnDefinitions =
            {
                new ColumnDefinition(GridLength.Auto),
                new ColumnDefinition(GridLength.Star)
            },
            ColumnSpacing = 10,
            RowSpacing = 4
        };
        AddRow(grid, 0, "Nome", _name);
        AddRow(grid, 1, "ID (hex)", _idEntry);
        AddRow(grid, 2, "SubType (hex)", _subtypeEntry);
        AddRow(grid, 3, "Posição", _position);
        AddRow(grid, 4, "X Flip", _xFlip);
        AddRow(grid, 5, "Y Flip", _yFlip);
        AddRow(grid, 6, "Long Distance", _longDistance);
        AddRow(grid, 7, "Remember State", _remember);

        _body = new VerticalStackLayout { Padding = new Thickness(10), Spacing = 8, IsVisible = false };
        _body.Children.Add(new Label
        {
            Text = "PROPRIEDADES",
            FontSize = 11,
            FontAttributes = FontAttributes.Bold,
            TextColor = Color.FromArgb("#AAB6C6")
        });
        _body.Children.Add(grid);
        _body.Children.Add(new Label
        {
            Text = "ID e SubType em hexadecimal (00–FF). A alteração é aplicada ao confirmar o campo.",
            FontSize = 10,
            TextColor = Color.FromArgb("#8291A5")
        });

        var stack = new VerticalStackLayout();
        stack.Children.Add(_empty);
        stack.Children.Add(_body);
        Content = new ScrollView { Content = stack };

        _idEntry.Completed += (_, _) => Apply();
        _subtypeEntry.Completed += (_, _) => Apply();
        _idEntry.Unfocused += (_, _) => Apply();
        _subtypeEntry.Unfocused += (_, _) => Apply();
        _xFlip.Toggled += (_, _) => Apply();
        _yFlip.Toggled += (_, _) => Apply();
    }

    private static void AddRow(Grid grid, int row, string caption, View value)
    {
        grid.RowDefinitions.Add(new RowDefinition(GridLength.Auto));
        var label = new Label
        {
            Text = caption,
            FontSize = 11,
            TextColor = Color.FromArgb("#8291A5"),
            VerticalTextAlignment = TextAlignment.Center
        };
        grid.Add(label, 0, row);
        grid.Add(value, 1, row);
    }

    public void Show(LevelObject? item, string name)
    {
        _updating = true;
        _current = item;
        _currentName = name;
        _empty.IsVisible = item is null;
        _body.IsVisible = item is not null;
        if (item is not null)
        {
            _name.Text = name;
            _idEntry.Text = item.Id.ToString("X2");
            _subtypeEntry.Text = item.SubType.ToString("X2");
            _position.Text = $"{item.X:X4}, {item.Y:X4}";
            _xFlip.IsToggled = item.XFlip;
            _yFlip.IsToggled = item.YFlip;
            _longDistance.Text = item.LongDistance ? "True" : "False";
            _remember.Text = item.RememberState ? "True" : "False";
        }
        _updating = false;
    }

    private void Apply()
    {
        if (_updating || _current is null) return;
        if (!byte.TryParse(_idEntry.Text, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out byte id) ||
            !byte.TryParse(_subtypeEntry.Text, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out byte subtype))
        {
            Show(_current, _currentName);
            return;
        }
        if (id == _current.Id && subtype == _current.SubType &&
            _xFlip.IsToggled == _current.XFlip && _yFlip.IsToggled == _current.YFlip) return;
        ApplyRequested?.Invoke(id, subtype, _xFlip.IsToggled, _yFlip.IsToggled);
    }
}
