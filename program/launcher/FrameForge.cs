// FrameForge.exe: starts forge.py with the program's own Python, under the program's own name and icon.
//
//   FrameForge.exe [...]        the window; further arguments go on to forge.py
//   FrameForge.exe --shortcuts  puts FrameForge on the desktop and in the Start menu
//
// The shortcuts carry the same AppUserModelID that forge.py gives its window. That is what lets Windows
// keep one taskbar icon, and pin this exe instead of Python.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("FrameForge")]
[assembly: AssemblyProduct("FrameForge")]
[assembly: AssemblyDescription("FrameForge")]

static class Launcher
{
    const string Id = "FrameForge"; // as in forge.py

    [STAThread]
    static int Main(string[] args)
    {
        string exe = Assembly.GetExecutingAssembly().Location, home = Path.GetDirectoryName(exe);
        try
        {
            if (args.Length > 0 && args[0] == "--shortcuts")
            {
                var places = args.Length > 1 ? new[] { args[1] } : new[] { Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), Environment.GetFolderPath(Environment.SpecialFolder.Programs) };
                foreach (var place in places)
                    Shortcut(Path.Combine(place, "FrameForge.lnk"), exe, home);
                return 0;
            }
            string python = Path.Combine(home, @".venv\Scripts\pythonw.exe"), script = Path.Combine(home, @"app\forge.py");
            if (!File.Exists(script)) script = Path.Combine(home, "forge.py"); // everything in one folder
            if (!File.Exists(python) || !File.Exists(script))
                throw new FileNotFoundException("FrameForge.exe는 프레임 포지 폴더 안에 있어야 합니다.\nFrameForge.exe must stay inside the FrameForge folder.\n\n찾지 못한 파일 / Missing file: " + (File.Exists(python) ? script : python));
            var line = new StringBuilder("-X utf8 " + Quoted(script));
            foreach (var arg in args) line.Append(' ').Append(Quoted(arg));
            Process.Start(new ProcessStartInfo(python, line.ToString()) { WorkingDirectory = home, UseShellExecute = false });
            return 0;
        }
        catch (Exception problem)
        {
            MessageBox.Show(problem.Message, "FrameForge", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    static string Quoted(string arg) { return "\"" + arg.Replace("\"", "\\\"") + "\""; }

    static void Shortcut(string file, string exe, string home)
    {
        var link = (IShellLinkW)new ShellLink();
        link.SetPath(exe);
        link.SetWorkingDirectory(home);
        link.SetIconLocation(exe, 0);
        var store = (IPropertyStore)link;
        var key = new PropertyKey { Format = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), Number = 5 }; // System.AppUserModel.ID
        var value = new PropVariant { Type = 31, Value = Marshal.StringToCoTaskMemUni(Id) }; // VT_LPWSTR
        try
        {
            store.SetValue(ref key, ref value);
            store.Commit();
            ((IPersistFile)link).Save(file, true);
        }
        finally { Marshal.FreeCoTaskMem(value.Value); }
    }
}

[ComImport, Guid("00021401-0000-0000-C000-000000000046")]
class ShellLink { }

[ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IShellLinkW // the order of the methods is the order in Windows
{
    void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int size, IntPtr data, uint flags);
    void GetIDList(out IntPtr list);
    void SetIDList(IntPtr list);
    void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder text, int size);
    void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string text);
    void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int size);
    void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string path);
    void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder text, int size);
    void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string text);
    void GetHotkey(out short key);
    void SetHotkey(short key);
    void GetShowCmd(out int show);
    void SetShowCmd(int show);
    void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int size, out int index);
    void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string path, int index);
    void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string path, uint reserved);
    void Resolve(IntPtr window, uint flags);
    void SetPath([MarshalAs(UnmanagedType.LPWStr)] string path);
}

[StructLayout(LayoutKind.Sequential, Pack = 4)]
struct PropertyKey { public Guid Format; public uint Number; }

[StructLayout(LayoutKind.Sequential)]
struct PropVariant { public ushort Type, R1, R2, R3; public IntPtr Value; public IntPtr More; }

[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPropertyStore
{
    void GetCount(out uint count);
    void GetAt(uint index, out PropertyKey key);
    void GetValue(ref PropertyKey key, out PropVariant value);
    void SetValue(ref PropertyKey key, ref PropVariant value);
    void Commit();
}
