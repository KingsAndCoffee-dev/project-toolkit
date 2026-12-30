# Two PCs: dashboard and connection

The scripts DSM uses to reach a second computer and show both on its PCs tab. Windows only.

1. Change the example addresses (`192.168.77.1` and `.2`) and names (`MAIN-PC`, `MSI`) to yours.
2. Make your own SSH key pair and put the public keys in a `config/` folder here, with the file names the scripts ask for. No keys are included.
3. Run `Configure-SSH-MainPC.ps1`, then `Bootstrap-SSH-MSI.ps1` on the second PC, then `Finalize-SSH-MainPC.ps1`.
4. Run `Dashboard/Install-Dashboard.ps1`.

These are cleaned copies and have not been run in this form. Read each script before running it; several need administrator rights.
