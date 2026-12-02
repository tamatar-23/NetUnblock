// NetUnblock - a simple GUI for GoodbyeDPI.
// Build: build.cmd (uses the C# compiler that ships with Windows / .NET Framework 4.x)
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.ServiceProcess;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("NetUnblock")]
[assembly: System.Reflection.AssemblyProduct("NetUnblock")]
[assembly: System.Reflection.AssemblyVersion("1.1.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("1.1.0.0")]

namespace NetUnblock
{
    internal class Mode
    {
        public string Name;
        public string Args;
        public Mode(string name, string args) { Name = name; Args = args; }
        public override string ToString() { return Name; }
    }

    internal class MainForm : Form
    {
        const string ServiceName = "NetUnblock";
        const string HostsBegin = "# NetUnblock-Discord BEGIN";
        const string HostsEnd = "# NetUnblock-Discord END";
        const string DiscordIp = "104.16.0.1";
        static readonly string[] DiscordHosts = {
            "discord.com", "discordapp.com", "gateway.discord.gg", "discord.gg",
            "cdn.discordapp.com", "media.discordapp.net", "images-ext-1.discordapp.net",
            "images-ext-2.discordapp.net", "updates.discord.com", "dl.discordapp.net",
            "status.discord.com", "latency.discord.media"
        };

        static readonly Mode[] Modes = {
            new Mode("Mode 1 - Fragment + reverse (recommended)", "-5 -e1 --native-frag --reverse-frag"),
            new Mode("Mode 2 - Fragment by SNI", "-9 --frag-by-sni"),
            new Mode("Mode 3 - Fake packets", "-9 --fake-gen=5 --fake-from-hex=160301"),
            new Mode("Mode 4 - Basic", "-9"),
        };

        [DllImport("dnsapi.dll")] static extern uint DnsFlushResolverCache();

        readonly string appDir = AppDomain.CurrentDomain.BaseDirectory;
        readonly string sysDir = Environment.SystemDirectory;
        string GdpiExe { get { return Path.Combine(appDir, "bin", "goodbyedpi.exe"); } }
        string HostsPath { get { return Path.Combine(sysDir, @"drivers\etc\hosts"); } }
        string SettingsPath { get { return Path.Combine(appDir, "settings.txt"); } }

        Process proc;
        Label status, dot;
        Button toggle, testBtn;
        ComboBox modeBox;
        CheckBox autoBox, discordBox;
        TextBox log;
        bool loading = true;
        bool exiting, trayTipShown;
        NotifyIcon tray;
        ToolStripMenuItem trayToggle;
        Icon iconOn, iconOff;

        static readonly Color Bg = Color.FromArgb(24, 26, 31);
        static readonly Color Panel = Color.FromArgb(34, 37, 44);
        static readonly Color Fg = Color.FromArgb(230, 232, 236);
        static readonly Color Muted = Color.FromArgb(150, 156, 168);
        static readonly Color Green = Color.FromArgb(46, 204, 113);
        static readonly Color Red = Color.FromArgb(231, 76, 60);
        static readonly Color Accent = Color.FromArgb(88, 101, 242);

        public MainForm()
        {
            SuspendLayout();
            AutoScaleDimensions = new SizeF(96f, 96f);
            AutoScaleMode = AutoScaleMode.Dpi;
            Text = "NetUnblock";
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(440, 512);
            BackColor = Bg; ForeColor = Fg;
            Font = new Font("Segoe UI", 10f);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            var title = new Label { Text = "NetUnblock", Font = new Font("Segoe UI Semibold", 18f), AutoSize = true, Location = new Point(20, 14) };
            var sub = new Label { Text = "Bypass DPI website blocking. No VPN, no speed loss.", ForeColor = Muted, AutoSize = true, Location = new Point(22, 50) };

            dot = new Label { Text = "●", Font = new Font("Segoe UI", 14f), AutoSize = true, Location = new Point(20, 84), ForeColor = Red };
            status = new Label { Text = "OFF", Font = new Font("Segoe UI Semibold", 12f), AutoSize = true, Location = new Point(44, 88) };

            toggle = new Button { Text = "START", Location = new Point(20, 122), Size = new Size(400, 56), FlatStyle = FlatStyle.Flat, BackColor = Accent, ForeColor = Color.White, Font = new Font("Segoe UI Semibold", 14f), Cursor = Cursors.Hand };
            toggle.FlatAppearance.BorderSize = 0;
            toggle.Click += delegate { if (IsRunning()) StopAll(); else StartManual(); };

            var modeLbl = new Label { Text = "Mode (try another if sites still don't open):", ForeColor = Muted, AutoSize = true, Location = new Point(20, 192) };
            modeBox = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Location = new Point(20, 214), Width = 400, BackColor = Panel, ForeColor = Fg, FlatStyle = FlatStyle.Flat };
            modeBox.Items.AddRange(Modes);
            modeBox.SelectedIndexChanged += delegate { OnModeChanged(); };

            autoBox = new CheckBox { Text = "Run automatically when Windows starts", AutoSize = true, Location = new Point(20, 252) };
            autoBox.CheckedChanged += delegate { if (!loading) SetAutostart(autoBox.Checked); };
            discordBox = new CheckBox { Text = "Discord fix (if the Discord app won't connect/update)", AutoSize = true, Location = new Point(20, 280) };
            discordBox.CheckedChanged += delegate { if (!loading) SetDiscordFix(discordBox.Checked); };

            testBtn = new Button { Text = "Test sites", Location = new Point(20, 312), Size = new Size(120, 32), FlatStyle = FlatStyle.Flat, BackColor = Panel, ForeColor = Fg, Cursor = Cursors.Hand };
            testBtn.FlatAppearance.BorderColor = Color.FromArgb(60, 64, 74);
            testBtn.Click += delegate { RunTests(); };

            log = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Location = new Point(20, 352), Size = new Size(400, 100), BackColor = Panel, ForeColor = Fg, BorderStyle = BorderStyle.None, Font = new Font("Consolas", 9f) };

            var donate = new Button { Text = "☕  Buy me a coffee", Location = new Point(20, 466), Size = new Size(190, 34), FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(255, 221, 0), ForeColor = Color.FromArgb(24, 26, 31), Font = new Font("Segoe UI Semibold", 10f), Cursor = Cursors.Hand };
            donate.FlatAppearance.BorderSize = 0;
            donate.Click += delegate { using (var d = new DonateForm()) d.ShowDialog(this); };
            var gh = new LinkLabel { Text = "GitHub", AutoSize = true, Location = new Point(370, 474), LinkColor = Muted, ActiveLinkColor = Fg };
            gh.LinkClicked += delegate { Util.OpenUrl(Donate.Get("github")); };

            Controls.AddRange(new Control[] { title, sub, dot, status, toggle, modeLbl, modeBox, autoBox, discordBox, testBtn, log, donate, gh });
            ResumeLayout(false);
            PerformLayout();

            SetupTray();
            LoadState();
            FormClosing += OnClosing;
            Resize += delegate { if (WindowState == FormWindowState.Minimized) HideToTray(); };
        }

        void Log(string s)
        {
            if (InvokeRequired) { BeginInvoke(new Action<string>(Log), s); return; }
            log.AppendText(DateTime.Now.ToString("HH:mm:ss") + "  " + s + Environment.NewLine);
        }

        // ---------- state ----------
        void LoadState()
        {
            int idx = 0;
            try { if (File.Exists(SettingsPath)) int.TryParse(File.ReadAllText(SettingsPath).Trim(), out idx); } catch { }
            if (idx < 0 || idx >= Modes.Length) idx = 0;
            modeBox.SelectedIndex = idx;
            autoBox.Checked = ServiceExists();
            discordBox.Checked = HostsHasBlock();
            loading = false;
            if (!File.Exists(GdpiExe)) Log("ERROR: bin\\goodbyedpi.exe not found next to the app.");
            else Log("Ready.");
            RefreshUi();
        }

        void OnModeChanged()
        {
            if (loading) return;
            try { File.WriteAllText(SettingsPath, modeBox.SelectedIndex.ToString()); } catch { }
            Log("Mode: " + Current.Args);
            if (ServiceExists()) { SetAutostart(false); SetAutostart(true); }
            else if (proc != null && !proc.HasExited) { StopManual(); StartManual(); }
        }

        Mode Current { get { return (Mode)modeBox.SelectedItem; } }

        bool IsRunning()
        {
            return (proc != null && !proc.HasExited) || ServiceRunning();
        }

        void RefreshUi()
        {
            bool on = IsRunning();
            dot.ForeColor = on ? Green : Red;
            status.Text = on ? (ServiceRunning() ? "ON (background service)" : "ON") : "OFF";
            toggle.Text = on ? "STOP" : "START";
            toggle.BackColor = on ? Red : Accent;
            if (tray != null)
            {
                tray.Icon = on ? iconOn : iconOff;
                tray.Text = on ? "NetUnblock - ON" : "NetUnblock - OFF";
                trayToggle.Text = on ? "Stop" : "Start";
            }
        }

        // ---------- tray / background ----------
        void SetupTray()
        {
            Icon baseIcon = null;
            try { baseIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            if (baseIcon == null) baseIcon = SystemIcons.Application;
            iconOn = DotIcon(baseIcon, Green);
            iconOff = DotIcon(baseIcon, Red);

            var menu = new ContextMenuStrip();
            menu.Items.Add("Open NetUnblock", null, delegate { ShowFromTray(); });
            trayToggle = new ToolStripMenuItem("Start", null, delegate { if (IsRunning()) StopAll(); else StartManual(); });
            menu.Items.Add(trayToggle);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Exit", null, delegate { ExitApp(); });
            menu.Items[0].Font = new Font(menu.Font, FontStyle.Bold);

            tray = new NotifyIcon { Icon = iconOff, Text = "NetUnblock", ContextMenuStrip = menu, Visible = true };
            tray.MouseClick += (s, e) => { if (e.Button == MouseButtons.Left) ShowFromTray(); };
        }

        static Icon DotIcon(Icon baseIcon, Color c)
        {
            var bmp = new Bitmap(32, 32);
            using (var g = Graphics.FromImage(bmp))
            {
                g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                g.DrawIcon(new Icon(baseIcon, 32, 32), new Rectangle(0, 0, 32, 32));
                g.FillEllipse(Brushes.White, 17, 17, 15, 15);
                using (var b = new SolidBrush(c)) g.FillEllipse(b, 19, 19, 11, 11);
            }
            return Icon.FromHandle(bmp.GetHicon());
        }

        void HideToTray()
        {
            Hide();
            if (!trayTipShown)
            {
                trayTipShown = true;
                tray.ShowBalloonTip(3000, "NetUnblock is still running",
                    "It keeps working in the background. Click the tray icon to open it, or right-click > Exit to turn it off.", ToolTipIcon.Info);
            }
        }

        public void ShowFromTray()
        {
            if (!IsHandleCreated) return;
            if (InvokeRequired) { BeginInvoke(new Action(ShowFromTray)); return; }
            Show();
            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
            Activate();
            BringToFront();
            RefreshUi();
        }

        void OnClosing(object sender, FormClosingEventArgs e)
        {
            if (!exiting && e.CloseReason != CloseReason.WindowsShutDown && e.CloseReason != CloseReason.TaskManagerClosing)
            {
                e.Cancel = true;   // X button: keep running in the tray
                HideToTray();
                return;
            }
            if (proc != null && !proc.HasExited) StopManual();
            tray.Visible = false;
            tray.Dispose();
        }

        void ExitApp()
        {
            exiting = true;
            Close();
        }

        // ---------- manual run ----------
        void StartManual()
        {
            if (!File.Exists(GdpiExe)) { Log("goodbyedpi.exe missing."); return; }
            KillStray();
            var psi = new ProcessStartInfo(GdpiExe, Current.Args)
            {
                WorkingDirectory = Path.GetDirectoryName(GdpiExe),
                CreateNoWindow = true, UseShellExecute = false
            };
            try
            {
                proc = Process.Start(psi);
                Thread.Sleep(800);
                if (proc.HasExited) Log("GoodbyeDPI exited (code " + proc.ExitCode + "). Run as administrator?");
                else Log("Started: " + Current.Args);
            }
            catch (Exception ex) { Log("Start failed: " + ex.Message); }
            RefreshUi();
        }

        void StopManual()
        {
            try { if (proc != null && !proc.HasExited) { proc.Kill(); proc.WaitForExit(3000); } } catch { }
            proc = null;
        }

        void StopAll()
        {
            StopManual();
            if (ServiceRunning())
            {
                Sc("stop " + ServiceName);
                Log("Background service stopped (it will start again at next boot while auto-start is on).");
            }
            KillStray();
            Log("Stopped.");
            RefreshUi();
        }

        void KillStray()
        {
            foreach (var p in Process.GetProcessesByName("goodbyedpi"))
            {
                try { if (!ServiceRunning()) { p.Kill(); p.WaitForExit(2000); } } catch { }
            }
        }

        // ---------- service (autostart) ----------
        bool ServiceExists()
        {
            return ServiceController.GetServices().Any(s => s.ServiceName == ServiceName);
        }

        bool ServiceRunning()
        {
            try
            {
                using (var sc = new ServiceController(ServiceName))
                    return sc.Status == ServiceControllerStatus.Running || sc.Status == ServiceControllerStatus.StartPending;
            }
            catch { return false; }
        }

        void SetAutostart(bool on)
        {
            if (on)
            {
                StopManual(); KillStray();
                string bin = "\\\"" + GdpiExe + "\\\" " + Current.Args;
                Sc("create " + ServiceName + " binPath= \"" + bin + "\" start= auto DisplayName= \"NetUnblock (GoodbyeDPI)\"");
                Sc("description " + ServiceName + " \"DPI bypass started by NetUnblock\"");
                Sc("start " + ServiceName);
                Log("Auto-start ON (runs in background at every boot).");
            }
            else
            {
                Sc("stop " + ServiceName);
                Sc("delete " + ServiceName);
                Log("Auto-start OFF.");
            }
            Thread.Sleep(500);
            RefreshUi();
        }

        void Sc(string args)
        {
            try
            {
                var p = Process.Start(new ProcessStartInfo(Path.Combine(sysDir, "sc.exe"), args)
                { CreateNoWindow = true, UseShellExecute = false, RedirectStandardOutput = true });
                p.StandardOutput.ReadToEnd();
                p.WaitForExit(10000);
            }
            catch (Exception ex) { Log("sc failed: " + ex.Message); }
        }

        // ---------- Discord hosts fix ----------
        bool HostsHasBlock()
        {
            try { return File.ReadAllText(HostsPath).Contains(HostsBegin); } catch { return false; }
        }

        void SetDiscordFix(bool on)
        {
            try
            {
                string text = File.Exists(HostsPath) ? File.ReadAllText(HostsPath) : "";
                text = RemoveBlock(text);
                if (on)
                {
                    var sb = new StringBuilder(text.TrimEnd('\r', '\n'));
                    sb.Append("\r\n\r\n").Append(HostsBegin).Append("\r\n");
                    foreach (var h in DiscordHosts) sb.Append(DiscordIp).Append(' ').Append(h).Append("\r\n");
                    sb.Append(HostsEnd).Append("\r\n");
                    text = sb.ToString();
                }
                File.SetAttributes(HostsPath, FileAttributes.Normal);
                File.WriteAllText(HostsPath, text, new UTF8Encoding(false));
                DnsFlushResolverCache();
                Log(on ? "Discord fix ON. Restart Discord (Quit from tray)." : "Discord fix OFF.");
            }
            catch (Exception ex) { Log("Hosts edit failed: " + ex.Message); }
        }

        static string RemoveBlock(string text)
        {
            int a = text.IndexOf(HostsBegin, StringComparison.Ordinal);
            if (a < 0) return text;
            int b = text.IndexOf(HostsEnd, a, StringComparison.Ordinal);
            b = b < 0 ? text.Length : b + HostsEnd.Length;
            return (text.Substring(0, a).TrimEnd('\r', '\n') + "\r\n" + text.Substring(b).TrimStart('\r', '\n'));
        }

        // ---------- tests ----------
        void RunTests()
        {
            testBtn.Enabled = false;
            Log("Testing...");
            var t = new Thread(() =>
            {
                string[] urls = { "https://www.reddit.com/", "https://store.steampowered.com/", "https://discord.com/", "https://www.google.com/" };
                foreach (var u in urls)
                {
                    var sw = Stopwatch.StartNew();
                    string res;
                    try
                    {
                        var req = (HttpWebRequest)WebRequest.Create(u);
                        req.Timeout = 8000; req.UserAgent = "Mozilla/5.0 NetUnblock";
                        req.AllowAutoRedirect = false;
                        using (var r = (HttpWebResponse)req.GetResponse()) res = "OK (" + (int)r.StatusCode + ")";
                    }
                    catch (WebException ex)
                    {
                        var r = ex.Response as HttpWebResponse;
                        res = r != null ? "OK (" + (int)r.StatusCode + ")" : "BLOCKED (" + ex.Status + ")";
                    }
                    Log(string.Format("{0,-28} {1}  {2} ms", new Uri(u).Host, res, sw.ElapsedMilliseconds));
                }
                BeginInvoke(new Action(() => testBtn.Enabled = true));
            });
            t.IsBackground = true;
            t.Start();
        }
    }

    internal static class Util
    {
        public static void OpenUrl(string url)
        {
            try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); }
            catch (Exception ex) { MessageBox.Show("Could not open browser: " + ex.Message); }
        }
    }

    // Reads donation settings embedded from src/donate.txt
    internal static class Donate
    {
        static System.Collections.Generic.Dictionary<string, string> cfg;
        public static string Get(string key)
        {
            if (cfg == null)
            {
                cfg = new System.Collections.Generic.Dictionary<string, string>();
                var s = typeof(Donate).Assembly.GetManifestResourceStream("donate.txt");
                if (s != null)
                    using (var r = new StreamReader(s))
                    {
                        string line;
                        while ((line = r.ReadLine()) != null)
                        {
                            line = line.Trim();
                            int i = line.IndexOf('=');
                            if (line.Length == 0 || line[0] == '#' || i < 0) continue;
                            cfg[line.Substring(0, i).Trim()] = line.Substring(i + 1).Trim();
                        }
                    }
            }
            string v;
            return cfg.TryGetValue(key, out v) ? v : "";
        }
    }

    internal class DonateForm : Form
    {
        public DonateForm()
        {
            SuspendLayout();
            AutoScaleDimensions = new SizeF(96f, 96f);
            AutoScaleMode = AutoScaleMode.Dpi;
            Text = "Support NetUnblock";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
            StartPosition = FormStartPosition.CenterParent;
            ClientSize = new Size(360, 520);
            BackColor = Color.FromArgb(24, 26, 31); ForeColor = Color.FromArgb(230, 232, 236);
            Font = new Font("Segoe UI", 10f);
            var muted = Color.FromArgb(150, 156, 168);

            var h1 = new Label { Text = "Thanks for supporting! ❤", Font = new Font("Segoe UI Semibold", 14f), AutoSize = true, Location = new Point(20, 14) };
            var india = new Label { Text = "India: pay with UPI", Font = new Font("Segoe UI Semibold", 11f), AutoSize = true, Location = new Point(20, 54) };
            var hint = new Label { Text = "Scan with GPay, PhonePe, Paytm or any UPI app", ForeColor = muted, AutoSize = true, Location = new Point(20, 78) };

            var qr = new PictureBox { Location = new Point(70, 104), Size = new Size(220, 220), SizeMode = PictureBoxSizeMode.Zoom, BackColor = Color.White };
            var s = typeof(DonateForm).Assembly.GetManifestResourceStream("upi_qr.png");
            if (s != null) qr.Image = Image.FromStream(s);

            string upi = Donate.Get("upi_id");
            var upiBox = new TextBox { Text = upi, ReadOnly = true, Location = new Point(20, 338), Width = 230, BackColor = Color.FromArgb(34, 37, 44), ForeColor = Color.FromArgb(230, 232, 236), BorderStyle = BorderStyle.FixedSingle, Font = new Font("Consolas", 10f) };
            var copy = new Button { Text = "Copy", Location = new Point(258, 336), Size = new Size(82, 28), FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(34, 37, 44), Cursor = Cursors.Hand };
            copy.Click += delegate { try { Clipboard.SetText(upi); copy.Text = "Copied!"; } catch { } };

            var intl = new Label { Text = "Outside India", Font = new Font("Segoe UI Semibold", 11f), AutoSize = true, Location = new Point(20, 386) };
            var intlBtn = new Button { Text = "☕  Support on Ko-fi (card / PayPal)", Location = new Point(20, 414), Size = new Size(320, 40), FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(255, 221, 0), ForeColor = Color.FromArgb(24, 26, 31), Font = new Font("Segoe UI Semibold", 10f), Cursor = Cursors.Hand };
            intlBtn.FlatAppearance.BorderSize = 0;
            intlBtn.Click += delegate { Util.OpenUrl(Donate.Get("international")); };

            var close = new Button { Text = "Close", Location = new Point(240, 470), Size = new Size(100, 32), FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(34, 37, 44), DialogResult = DialogResult.OK, Cursor = Cursors.Hand };
            CancelButton = close;
            Shown += delegate { ActiveControl = close; upiBox.SelectionLength = 0; };

            Controls.AddRange(new Control[] { h1, india, hint, qr, upiBox, copy, intl, intlBtn, close });
            ResumeLayout(false);
            PerformLayout();
        }
    }

    internal static class Program
    {
        [STAThread]
        static void Main()
        {
            ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; // TLS 1.2
            bool created;
            using (var showSignal = new EventWaitHandle(false, EventResetMode.AutoReset, "NetUnblock_Show", out created))
            {
                // Already running (maybe hidden in the tray): ask that copy to show its window.
                if (!created) { showSignal.Set(); return; }
                Application.EnableVisualStyles();
                var form = new MainForm();
                var t = new Thread(() => { while (showSignal.WaitOne()) form.ShowFromTray(); });
                t.IsBackground = true;
                t.Start();
                Application.Run(form);
            }
        }
    }
}
