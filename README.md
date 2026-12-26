# Shell model calculations

A click-and-choose interface for nuclear shell-model calculations on your own computer (Mac, Linux or Windows). Pick a nucleus, a valence space and an interaction, and it shows the level scheme, B(E2) and B(M1) values and branching ratios.

**This is only a user interface.** The calculations are done by [KSHELL](https://sites.google.com/alumni.tsukuba.ac.jp/kshell-nuclear) and [BIGSTICK](https://github.com/cwjsdsu/BigstickPublick), with interactions published by the authors listed under [Credits](#credits-and-citations). Please cite them, not this page.

![Two calculations side by side in the interface](docs/interface.jpg)

## Install

Nothing needs to be installed beforehand, and you do not need an administrator password (except for Apple's own tools on a new Mac). You need an internet connection and about 2 GB of disk space.

### The quickest way

**Mac and Linux:** open the Terminal app, paste this line and press Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/Rooitier/shell-model-calculations/main/install.sh | bash
```

**Windows 10 and 11:** open PowerShell from the Start menu (the normal one, not as administrator), paste this line and press Enter:

```powershell
irm https://raw.githubusercontent.com/Rooitier/shell-model-calculations/main/install.ps1 | iex
```

It installs into a folder `shell-model-calculations` in your home folder, tests both codes on 20Ne, and opens the interface in your browser. If your Linux says `curl: command not found`, use `wget -qO- https://raw.githubusercontent.com/Rooitier/shell-model-calculations/main/install.sh | bash`.

### By double-clicking

1. Press the green **Code** button above, then **Download ZIP**, and unzip it. On Mac and Linux, put the folder somewhere without spaces in its path, such as your home folder or Documents.
2. **Mac:** double-click `Install on Mac.command`. The first time, macOS says it cannot check the file, because it is not signed by a paid Apple developer account. Open **System Settings > Privacy & Security**, scroll down and press **Open Anyway**, then double-click it again. The one-line command above avoids this.
   **Linux:** right-click `Install on Linux.sh` and choose **Run as a Program** (on some desktops: allow executing it under Properties first).
   **Windows:** double-click `Install on Windows.bat`. If Windows says it protected your PC, press **More info**, then **Run anyway**. This appears because the file is not signed by a paid certificate.

On a Mac that has never been used for programming, a window from Apple asks to install the Command Line Tools. Press **Install**; the script waits and continues by itself.

## Start it again

- **Mac:** double-click `Start Shell Model.command` in the folder.
- **Windows:** open **Shell Model Calculations** from the Start menu.
- **Linux:** open **Shell Model Calculations** from the applications menu, or run `Start Shell Model.command` in a terminal.

The page opens at http://127.0.0.1:8765 and is only visible to your own computer. Keep the Terminal (or black) window open while you use it, and close it to stop.

## What the installer does

- It puts its own compiler, OpenBLAS and Python (from [conda-forge](https://conda-forge.org)) in `tools/`, inside this folder. Compilers, Python, Homebrew, conda and shell settings you already have are not used or changed.
- It downloads KSHELL ver.4 and BIGSTICK 8.0.0 from their authors' own pages and builds them in `kshell/` and `bigstick/`. They are not copied into this repository.
- On Linux it also adds one menu entry, `~/.local/share/applications/shell-model-calculations.desktop`, and on Windows one Start menu shortcut.

To update, run the installer again with the one-line command. To uninstall, delete the folder (and on Linux and Windows the menu entry). Your calculations are in `interface/runs`, so keep that folder if you need them.

## If something goes wrong

- **A download failed, or GitHub answers "503":** run the installer again. It continues where it stopped.
- **KSHELL could not be downloaded:** get "KSHELL ver.4" from the [KSHELL download page](https://sites.google.com/alumni.tsukuba.ac.jp/kshell-nuclear/d), save it in this folder as `kshell.tar.gz` and run the installer again.
- **You moved the folder:** run the installer again. Your calculations are kept.
- **Anything else:** the logs are in `tools/logs`.

## What it can do

- Choose the valence space (p, sd, pf, p-sd, sd-pf, f5pg9, 100Sn and 132Sn regions), switch orbits off or limit them, and limit excitations across shells.
- Levels, spins, orbit occupations, E2 and M1 transitions and branching ratios, with your own effective charges and g-factors.
- Compare up to three results side by side: another code, another interaction, or another valence space.
- Save the level scheme as a picture and the results as tables.

Branching ratios count E2 and M1 gamma decay only. Large spaces need limits to fit on a normal computer; the page shows the size before you start. On Windows KSHELL keeps its working vectors in memory instead of on disk, so the largest spaces need more memory there. In our checks on 17 nuclei from 12C to 135Te, the two codes agreed to 0.2 keV in energy.

`interface/README.md` describes the files.

## Credits and citations

If you publish results, please cite the code and the interaction you used.

**KSHELL**, by N. Shimizu (University of Tsukuba) and collaborators. Its authors allow academic use only.
- N. Shimizu, T. Mizusaki, Y. Utsuno and Y. Tsunoda, [Comput. Phys. Commun. 244, 372 (2019)](https://doi.org/10.1016/j.cpc.2019.06.011)
- N. Shimizu, [arXiv:1310.5431](https://arxiv.org/abs/1310.5431) (2013)

**BIGSTICK**, by C. W. Johnson (San Diego State University) and collaborators. MIT licence.
- C. W. Johnson, W. E. Ormand and P. G. Krastev, [Comput. Phys. Commun. 184, 2761 (2013)](https://doi.org/10.1016/j.cpc.2013.07.022)
- C. W. Johnson, W. E. Ormand, K. S. McElvain and H. Shan, [arXiv:1801.08432](https://arxiv.org/abs/1801.08432) (2018)

**Interactions**, as distributed with KSHELL:

| Interaction | Reference |
| --- | --- |
| Cohen-Kurath | S. Cohen and D. Kurath, [Nucl. Phys. 73, 1 (1965)](https://doi.org/10.1016/0029-5582(65)90148-3) |
| YSOX | C. Yuan, T. Suzuki, T. Otsuka, F. Xu and N. Tsunoda, [Phys. Rev. C 85, 064324 (2012)](https://doi.org/10.1103/PhysRevC.85.064324) |
| USD | B. A. Brown and B. H. Wildenthal, [Annu. Rev. Nucl. Part. Sci. 38, 29 (1988)](https://doi.org/10.1146/annurev.ns.38.120188.000333) |
| USDA, USDB | B. A. Brown and W. A. Richter, [Phys. Rev. C 74, 034315 (2006)](https://doi.org/10.1103/PhysRevC.74.034315)<br>W. A. Richter, S. Mkhize and B. A. Brown, [Phys. Rev. C 78, 064302 (2008)](https://doi.org/10.1103/PhysRevC.78.064302) |
| SDPF-M | Y. Utsuno, T. Otsuka, T. Mizusaki and M. Honma, [Phys. Rev. C 60, 054315 (1999)](https://doi.org/10.1103/PhysRevC.60.054315) |
| SDPF-MU | Y. Utsuno, T. Otsuka, B. A. Brown, M. Honma, T. Mizusaki and N. Shimizu, [Phys. Rev. C 86, 051301(R) (2012)](https://doi.org/10.1103/PhysRevC.86.051301) |
| KB3 | A. Abzouzi, E. Caurier and A. P. Zuker, [Phys. Rev. Lett. 66, 1134 (1991)](https://doi.org/10.1103/PhysRevLett.66.1134) |
| KB3G | A. Poves, J. Sánchez-Solano, E. Caurier and F. Nowacki, [Nucl. Phys. A 694, 157 (2001)](https://doi.org/10.1016/S0375-9474(01)00967-8) |
| FPD6 | W. A. Richter, M. G. van der Merwe, R. E. Julies and B. A. Brown, [Nucl. Phys. A 523, 325 (1991)](https://doi.org/10.1016/0375-9474(91)90007-S) |
| GXPF1 | M. Honma, T. Otsuka, B. A. Brown and T. Mizusaki, [Phys. Rev. C 65, 061301(R) (2002)](https://doi.org/10.1103/PhysRevC.65.061301) |
| GXPF1A | M. Honma, T. Otsuka, B. A. Brown and T. Mizusaki, [Eur. Phys. J. A 25, Suppl. 1, 499 (2005)](https://doi.org/10.1140/epjad/i2005-06-032-2) |
| JUN45 | M. Honma, T. Otsuka, T. Mizusaki and M. Hjorth-Jensen, [Phys. Rev. C 80, 064323 (2009)](https://doi.org/10.1103/PhysRevC.80.064323) |
| SNBG1, SNBG3 | M. Honma, T. Otsuka, T. Mizusaki and M. Hjorth-Jensen, RIKEN Accel. Prog. Rep. 45, 35 (2012) |
| SN100PN, CWG | B. A. Brown, N. J. Stone, J. R. Stone, I. S. Towner and M. Hjorth-Jensen, [Phys. Rev. C 71, 044317 (2005)](https://doi.org/10.1103/PhysRevC.71.044317) |
| jj46 | C. Yuan, Z. Liu, F. Xu *et al.*, [Phys. Lett. B 762, 237 (2016)](https://doi.org/10.1016/j.physletb.2016.09.030) |

## Licence

The interface and the installers in this repository are under the [MIT licence](LICENSE). It does not cover KSHELL, BIGSTICK or the interaction files, which the installer downloads from their authors and which keep their own terms. KSHELL is for academic use only.
