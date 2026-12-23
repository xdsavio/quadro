// Inicializador do Quadro para Windows x64.
using System;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Net;
using System.Security.Cryptography;
using System.Threading.Tasks;
using System.Windows.Forms;

class Quadro {
    const string PythonURL = "https://www.python.org/ftp/python/3.14.8/python-3.14.8-embed-amd64.zip";
    const string PythonHash = "a93abe456ab01bd96d7a085b3cdb6566b3063f4241360d114142fbdb07f0a310";
    static readonly string Source = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "_internal");

    static string Hash(string file) {
        using (var input = File.OpenRead(file))
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "").ToLowerInvariant();
    }
    static ProcessStartInfo Command(string dir, string arguments) {
        var info = new ProcessStartInfo(Path.Combine(dir, "python.exe"), "-I -B -X utf8 " + arguments);
        info.WorkingDirectory = Source;
        info.UseShellExecute = false;
        info.CreateNoWindow = true;
        foreach (string key in new string[]{"PYTHONPATH","PYTHONHOME","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","IMAGEIO_FFMPEG_EXE"})
            info.EnvironmentVariables.Remove(key);
        return info;
    }
    static void Setup(string dest, Action<int> progress) {
        string parent = Path.GetDirectoryName(dest);
        Directory.CreateDirectory(parent);
        string temp = Path.Combine(parent, Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try {
            InstallFiles(temp, dest, progress);
        } finally {
            try { ClearSetup(new DirectoryInfo(temp)); }
            catch (IOException) {} catch (UnauthorizedAccessException) {}
        }
    }
    static void ClearSetup(DirectoryInfo folder) {
        if ((folder.Attributes & FileAttributes.ReparsePoint) != 0) return;
        foreach (var entry in folder.EnumerateFileSystemInfos()) {
            if ((entry.Attributes & FileAttributes.ReparsePoint) != 0) continue;
            if (entry is DirectoryInfo) ClearSetup((DirectoryInfo)entry);
            else entry.Delete();
        }
        folder.Delete();
    }
    static void InstallFiles(string temp, string dest, Action<int> progress) {
        string zip = Path.Combine(temp,"python.zip");
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        using (var web = new WebClient()) {
            web.Headers[HttpRequestHeader.UserAgent] = "Quadro for Windows";
            web.DownloadFile(PythonURL, zip);
        }
        if (Hash(zip) != PythonHash) throw new InvalidDataException();
        string dir = Path.Combine(temp,"runtime");
        ZipFile.ExtractToDirectory(zip, dir);
        File.Delete(zip);
        File.WriteAllText(Path.Combine(dir,"python314._pth"), "python314.zip\n.\nLib\\site-packages\nimport site\n");
        progress(9);
        var info = Command(dir, "preparar.py");
        info.RedirectStandardOutput = true;
        using (var proc = Process.Start(info)) {
            string line;
            while ((line = proc.StandardOutput.ReadLine()) != null) {
                int n;
                if (int.TryParse(line, out n) && n >= 0 && n <= 98) progress(9 + n * 9 / 10);
            }
            proc.WaitForExit();
            if (proc.ExitCode != 0) throw new IOException();
        }
        var test = Command(dir, "-c \"import sys;sys.path.insert(0,'.');import app\"");
        using (var proc = Process.Start(test)) {
            proc.WaitForExit();
            if (proc.ExitCode != 0) throw new InvalidDataException();
        }
        Directory.Move(dir, dest);

    }
    static void FirstRun(string dir) {
        Application.EnableVisualStyles();
        using (var form = new Form()) {
            form.Text = "Quadro";
            form.Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            form.StartPosition = FormStartPosition.CenterScreen;
            form.ClientSize = new Size(460,152);
            form.FormBorderStyle = FormBorderStyle.FixedDialog;
            form.ControlBox = false;
            form.BackColor = Color.FromArgb(24,25,32);
            form.ForeColor = Color.White;
            var title = new Label {Text="Preparando o Quadro", Left=24, Top=22, Width=410, Height=34, Font=new Font("Segoe UI",15,FontStyle.Bold)};
            var caption = new Label {Text="Baixando os componentes para Windows…", Left=26, Top=65, Width=410, Height=25, Font=new Font("Segoe UI",10)};
            var bar = new ProgressBar {Left=27,Top=107,Width=406,Height=10};
            form.Controls.AddRange(new Control[] {title,caption,bar});
            Exception error = null;
            form.Shown += async delegate {
                try {
                    await Task.Run(() => Setup(dir, n => form.Invoke(new Action(() => {
                        bar.Value = n;
                        if (n >= 85) caption.Text = "Instalando e verificando os componentes…";
                    }))));
                } catch (Exception e) { error = e; }
                form.Close();
            };
            form.ShowDialog();
            if (error != null) throw error;
        }
    }
    [STAThread]
    static int Main(string[] args) {
        bool quiet = args.Length > 0;
        try {
            string cache = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Quadro", "Bibliotecas", "3148-" + Hash(Path.Combine(Source,"windows.lock")).Substring(0,24));
            if (!File.Exists(Path.Combine(cache,"python.exe"))) {
                if (quiet) Setup(cache, n => {});
                else FirstRun(cache);
            }
            foreach (string a in args)
                if (!System.Text.RegularExpressions.Regex.IsMatch(a, @"\A[a-zA-Z0-9.\-]+\z")) return 2;
            string run = "-c \"import sys,runpy;sys.path.insert(0,'.');runpy.run_path('app.py',run_name='__main__')\" ";
            var info = Command(cache,run + string.Join(" ",args));
            using (var proc = Process.Start(info)) {
                if (!quiet) return 0;
                proc.WaitForExit();
                return proc.ExitCode;
            }
        } catch (Exception error) {
            if (quiet) Console.Error.WriteLine(error);
            if (!quiet) MessageBox.Show("Não foi possível abrir o Quadro. Extraia o ZIP inteiro, confira a internet e o espaço em disco e tente novamente.", "Quadro");
            return 1;
        }
    }
}
