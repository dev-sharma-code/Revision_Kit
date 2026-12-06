-- Open in macOS Script Editor and click Run. No Terminal window is used.
use scripting additions

set chosenFolder to choose folder with prompt "Choose the unzipped RevisionKit folder (the folder containing launch.py):"
set projectPath to POSIX path of chosenFolder
set launchPath to projectPath & "launch.py"
try
	do shell script "test -f " & quoted form of launchPath
on error
	display alert "Choose the RevisionKit folder" message "It should contain launch.py. Unzip the project, then click Run again."
	return
end try
set locatePython to "for p in /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do if [ -x \"$p\" ]; then printf '%s' \"$p\"; exit 0; fi; done; exit 1"
try
	set py to do shell script locatePython
on error
	display alert "Install Python 3.12 first" message "Download the macOS installer from python.org, then return here and click Run."
	return
end try
try
	with timeout of 900 seconds
		do shell script quoted form of py & " " & quoted form of launchPath & " >" & quoted form of (projectPath & "setup.log") & " 2>&1"
	end timeout
on error
	display alert "Revision Kit did not open" message "See setup.log and revisionkit.log in the RevisionKit folder. For the first run, check that you have internet for package installation."
end try
