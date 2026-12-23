// Assistente independente: o Windows bloqueia o executável enquanto ele está aberto.
using System;
using System.IO;
using System.Diagnostics;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

class EstanteUpdate {
    static string program;
    static bool plain(string path) {
        return (File.GetAttributes(path) & FileAttributes.ReparsePoint)==0;
    }
    static void checkTree(string dir) {
        if(!plain(dir)) throw new IOException();
        foreach(string f in Directory.EnumerateFileSystemEntries(dir)) {
            if(!plain(f)) throw new IOException();
            if(Directory.Exists(f)) checkTree(f);
        }
    }
    static void move(string from,string to,string part) {
        string src=Path.Combine(from,part), dst=Path.Combine(to,part);
        for(int i=0;;i++) {
            try {
                if(part=="_internal") Directory.Move(src,dst);
                else File.Move(src,dst);
                return;
            } catch(IOException) { if(i==14) throw; Thread.Sleep(200); }
        }
    }
    static Process launch(string root,string args) {
        var info=new ProcessStartInfo(Path.Combine(root,program),args);
        info.WorkingDirectory=root;
        info.UseShellExecute=false;
        info.EnvironmentVariables["PYINSTALLER_RESET_ENVIRONMENT"]="1";
        return Process.Start(info);
    }
    static void notify(string msg,bool test) {
        if(!test) MessageBox.Show(msg,"Quadro",MessageBoxButtons.OK,MessageBoxIcon.Warning);
    }
    static int Main(string[] args) {
        bool test=args.Length==3 && args[2]=="--teste";
        var folder=new DirectoryInfo(AppDomain.CurrentDomain.BaseDirectory);
        if(args.Length<2 || !Regex.IsMatch(args[1],@"^\d+\.\d+\.\d+$")
           || !Regex.IsMatch(folder.Name,@"^\.estante-update-[a-z0-9_]{8}$") || folder.Parent==null)
            return 2;
        string root=folder.Parent.FullName;
        string product=Directory.Exists(Path.Combine(folder.FullName,"Quadro")) ? "Quadro" : "Estante";
        program=product+".exe";
        string[] Parts={"_internal","Como usar.txt",program};
        string next=Path.Combine(folder.FullName,product);
        string old=Path.Combine(folder.FullName,"Anterior");
        var saved=new Stack<string>();
        var installed=new Stack<string>();
        try {
            if(!test) {
                int pid=int.Parse(args[0]);
                try {
                    using(var p=Process.GetProcessById(pid))
                        if(!p.WaitForExit(60000)) throw new IOException();
                } catch(ArgumentException) { /* Já terminou. */ }
            }
            if(!plain(root) || !plain(folder.FullName) || Directory.Exists(old)) throw new IOException();
            checkTree(next);
            checkTree(Path.Combine(root,"_internal"));
            if(!File.Exists(Path.Combine(next,"_internal","EstanteUpdate.exe"))) throw new IOException();
            foreach(var name in Parts) {
                if(!plain(Path.Combine(next,name))) throw new IOException();
                if(name!="Como usar.txt" && !plain(Path.Combine(root,name))) throw new IOException();
            }
            Directory.CreateDirectory(old);
            foreach(var name in Parts) {
                if(name=="Como usar.txt" && !File.Exists(Path.Combine(root,name))) continue;
                move(root,old,name);
                saved.Push(name);
            }
            foreach(var name in Parts) {
                move(next,root,name);
                installed.Push(name);
            }
            using(var verify=launch(root,"--health "+args[1])) {
                if(!verify.WaitForExit(60000)) {
                    verify.Kill();
                    verify.WaitForExit();
                    throw new IOException();
                }
                if(verify.ExitCode!=0) throw new IOException();
            }
            if(!test) launch(root,"");
        } catch(Exception) {
            try {
                while(installed.Count>0) move(root,next,installed.Pop());
                while(saved.Count>0) move(old,root,saved.Pop());
                if(!test) launch(root,"");
                notify("Falha na atualização. A versão anterior foi mantida.",test);
                return 1;
            } catch(Exception) {
                notify("Feche o Quadro. Os arquivos de recuperação estão em "+folder.FullName,test);
                return 3;
            }
        }
        // Só o conteúdo reservado da instalação anterior, após a validação.
        try {
            checkTree(old);
            Directory.Delete(old,true);
            Directory.Delete(next);
        } catch(IOException) {} catch(UnauthorizedAccessException) {}
        return 0;
    }
}
