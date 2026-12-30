// FrameSearch.exe: starts FrameSearch\run.py with FrameForge's Python, under Frame Search's own name and icon.
// It stands beside FrameForge.exe. Built like it (FrameForge.cs).
//
// Each start keeps a Start menu shortcut with the AppUserModelID that run.py gives its window. That is what lets
// Windows keep one taskbar icon, and pin this exe instead of Python.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("Frame Search")]
[assembly: AssemblyProduct("Frame Search")]
[assembly: AssemblyDescription("Frame Search")]

static class Launcher
{
    const string Id = "FrameSearch"; // as in run.py

    [STAThread]
    static int Main(string[] args)
    {
        string exe = Assembly.GetExecutingAssembly().Location, home = Path.GetDirectoryName(exe);
        try
        {
            string python = Path.Combine(home, @".venv\Scripts\pythonw.exe"), script = Path.Combine(home, @"app\FrameSearch\run.py");
            if (!File.Exists(script)) script = Path.Combine(home, @"FrameSearch\run.py"); // everything in one folder
            if (!File.Exists(python) || !File.Exists(script))
                throw new FileNotFoundException("FrameSearch.exe는 프레임 포지 폴더(FrameForge.exe 옆)에 있어야 합니다.\n찾지 못한 파일: " + (File.Exists(python) ? script : python));
            try { Shortcut(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "Frame Search.lnk"), exe, home); }
            catch (Exception) { } // the program starts all the same
            var line = new StringBuilder("-X utf8 -B " + Quoted(script));
            foreach (var arg in args) line.Append(' ').Append(Quoted(arg));
            Process.Start(new ProcessStartInfo(python, line.ToString()) { WorkingDirectory = home, UseShellExecute = false });
            return 0;
        }
        catch (Exception problem)
        {
            MessageBox.Show(problem.Message, "Frame Search", MessageBoxButtons.OK, MessageBoxIcon.Error);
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
