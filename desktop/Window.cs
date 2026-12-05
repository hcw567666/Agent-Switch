using System;
using System.IO;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

class SwitchWindow : Form {
    readonly WebView2 view = new WebView2 { Dock = DockStyle.Fill };
    Process service;
    [STAThread] static void Main() {
        Application.EnableVisualStyles();
        Application.Run(new SwitchWindow());
    }
    SwitchWindow() {
        Text = "Agent Switch";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(1240,820);
        MinimumSize = new Size(820,560);
        Controls.Add(view);
        Shown += Start;
        FormClosed += delegate { if(service != null && !service.HasExited) service.StandardInput.Close(); };
    }
    async void Start(object sender, EventArgs args) {
        try {
            var exe = Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"engine","switch-core.exe");
            service = Process.Start(new ProcessStartInfo(exe) {
                UseShellExecute=false, CreateNoWindow=true, RedirectStandardInput=true, RedirectStandardOutput=true
            });
            var url = await service.StandardOutput.ReadLineAsync();
            if (IsDisposed) return;
            if (url == null) throw new Exception("Agent Switch could not start. Extract the full application folder.");
            var origin = new Uri(url).GetLeftPart(UriPartial.Authority);
            var profile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"AgentSwitch","WebView");
            var env = await CoreWebView2Environment.CreateAsync(null,profile);
            if (IsDisposed) return;
            await view.EnsureCoreWebView2Async(env);
            var core = view.CoreWebView2;
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.Settings.IsStatusBarEnabled=false;
            core.NavigationStarting += (s,e) => e.Cancel = !e.Uri.StartsWith(origin+"/",StringComparison.Ordinal);
            core.NewWindowRequested += (s,e) => e.Handled=true;
            core.WebMessageReceived += (s,e) => {
                if (!e.Source.StartsWith(origin+"/",StringComparison.Ordinal) || e.WebMessageAsJson!="\"pick\"") return;
                using(var dialog=new FolderBrowserDialog { ShowNewFolderButton=false }) {
                    if(dialog.ShowDialog(this)==DialogResult.OK) core.PostWebMessageAsString(dialog.SelectedPath);
                }
            };
            core.Navigate(url);
        } catch(Exception ex) {
            if(!IsDisposed) { MessageBox.Show(this,ex.Message,"Agent Switch"); Close(); }
        }
    }
}
