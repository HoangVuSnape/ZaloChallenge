import subprocess

try:
    out = subprocess.check_output('wmic process get ProcessId,CommandLine', shell=True, text=True, errors='replace')
    found = False
    for line in out.splitlines():
        if 'auto_keepalive' in line:
            print("FOUND RUNNING:", line)
            found = True
    if not found:
        print("auto_keepalive is NOT running currently.")
except Exception as e:
    print("Error:", e)
