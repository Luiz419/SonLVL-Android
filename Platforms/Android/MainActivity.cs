using Android.App;
using Android.Content;
using Android.Content.PM;
using Microsoft.Maui;

[assembly: Android.Manifest.UsesPermission(Android.Manifest.Permission.ManageExternalStorage)]

namespace SonLVL.Mobile;

[Activity(Theme = "@style/Maui.SplashTheme",
          MainLauncher = true,
          LaunchMode = LaunchMode.SingleTop,
          ConfigurationChanges = ConfigChanges.ScreenSize | ConfigChanges.Orientation
              | ConfigChanges.UiMode | ConfigChanges.ScreenLayout
              | ConfigChanges.SmallestScreenSize | ConfigChanges.Density)]
public class MainActivity : MauiAppCompatActivity
{
    protected override void OnActivityResult(int requestCode, Result resultCode, Intent? data)
    {
        base.OnActivityResult(requestCode, resultCode, data);
        if (requestCode == FolderImporter.RequestCode)
            FolderImporter.Complete(resultCode == Result.Ok ? data?.Data : null);
    }
}
