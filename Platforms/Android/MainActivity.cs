using Android.App;
using Android.Content;
using Android.Content.PM;
using Android.OS;
using Microsoft.Maui;

[assembly: Android.App.UsesPermission("android.permission.MANAGE_EXTERNAL_STORAGE")]

namespace SonLVL.Mobile;

[Activity(Theme = "@style/Maui.SplashTheme",
          MainLauncher = true,
          LaunchMode = LaunchMode.SingleTop,
          ConfigurationChanges = ConfigChanges.ScreenSize | ConfigChanges.Orientation
              | ConfigChanges.UiMode | ConfigChanges.ScreenLayout
              | ConfigChanges.SmallestScreenSize | ConfigChanges.Density)]
public class MainActivity : MauiAppCompatActivity
{
    protected override void OnCreate(Bundle? savedInstanceState)
    {
        base.OnCreate(savedInstanceState);
#if ANDROID
        if (Build.VERSION.SdkInt >= BuildVersionCodes.R && !Android.OS.Environment.IsExternalStorageManager)
        {
            var prefs = Android.App.Application.Context.GetSharedPreferences("SonLVLMobilePermissions", FileCreationMode.Private);
            bool prompted = prefs?.GetBoolean("all_files_prompted", false) ?? false;
            if (!prompted)
            {
                prefs?.Edit()?.PutBoolean("all_files_prompted", true)?.Apply();
                new Android.App.AlertDialog.Builder(this)
                    .SetTitle("Permissão de armazenamento")
                    .SetMessage("O SonLVL Mobile precisa de acesso a todos os arquivos para trabalhar com decomps e a pasta data em /storage/emulated/0/SonLVL-Android/data. Na próxima tela, habilite ‘Permitir gerenciamento de todos os arquivos’ e volte ao aplicativo.")
                    .SetPositiveButton("Abrir configurações", (_, _) =>
                    {
                        var intent = new Intent(Android.Provider.Settings.ActionManageAppAllFilesAccessPermission,
                            Android.Net.Uri.Parse("package:" + PackageName));
                        StartActivity(intent);
                    })
                    .SetNegativeButton("Agora não", (_, _) => { })
                    .Show();
            }
        }
#endif
    }

    protected override void OnActivityResult(int requestCode, Result resultCode, Intent? data)
    {
        base.OnActivityResult(requestCode, resultCode, data);
        if (requestCode == FolderImporter.RequestCode)
            FolderImporter.Complete(resultCode == Result.Ok ? data?.Data : null);
    }
}
