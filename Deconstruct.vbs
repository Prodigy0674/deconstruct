Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
pywExe = baseDir & "\.venv\Scripts\pythonw.exe"
serverScript = baseDir & "\server.py"

If Not fso.FileExists(pywExe) Then
    MsgBox "Virtual environment not found. Please run Instalar.bat first.", 16, "Deconstruct"
    WScript.Quit 1
End If

Function IsServerReady()
    On Error Resume Next
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    http.setTimeouts 500, 500, 500, 500
    http.Open "GET", "http://127.0.0.1:8765/api/health", False
    http.Send
    IsServerReady = (Err.Number = 0 And http.Status = 200)
    On Error GoTo 0
End Function

startedServer = False
If Not IsServerReady() Then
    shell.CurrentDirectory = baseDir
    shell.Run """" & pywExe & """ """ & serverScript & """", 0, False
    startedServer = True
    For i = 1 To 30
        WScript.Sleep 300
        If IsServerReady() Then Exit For
    Next
End If

localAppData = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
profileDir = localAppData & "\Deconstruct\AppProfile"
edgePath = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
edgePath64 = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
chromePath = "C:\Program Files\Google\Chrome\Application\chrome.exe"

browserCmd = ""
If fso.FileExists(edgePath) Then
    browserCmd = """" & edgePath & """ --app=http://127.0.0.1:8765 --user-data-dir=""" & profileDir & """"
ElseIf fso.FileExists(edgePath64) Then
    browserCmd = """" & edgePath64 & """ --app=http://127.0.0.1:8765 --user-data-dir=""" & profileDir & """"
ElseIf fso.FileExists(chromePath) Then
    browserCmd = """" & chromePath & """ --app=http://127.0.0.1:8765 --user-data-dir=""" & profileDir & """"
End If

If browserCmd <> "" Then
    ' Wait until the Deconstruct app window is closed, then stop the server
    shell.Run browserCmd, 1, True
    If startedServer Then
        shell.Run "powershell -NoProfile -WindowStyle Hidden -Command ""$p = (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue).OwningProcess; if ($p) { Stop-Process -Id $p -Force }""", 0, True
    End If
Else
    shell.Run "http://127.0.0.1:8765", 1, False
End If
