# Shell-model interface

- `server.py`: runs kshell and BIGSTICK and serves the page to this computer only. Python standard library, nothing to install.
- `bigstick.py`: translates a kshell `.snt` interaction for BIGSTICK, reads its results, and works out B(E2) and B(M1) from its densities with kshell's operators.
- `static/index.html`: the page.
- `dims.py`: counts configurations before a run. BIGSTICK's own count must match, or the run is refused.
- `check.py`: the installer's test, 20Ne in both codes.
- `runs/`: one folder per calculation. Delete a folder to remove it from the list.

To add a valence space, put its `.snt` file in `../kshell/snt` and restart. To give it a proper name and place in the list, add it to `SP` in `static/index.html`.

"Compare with..." repeats a run with another interaction or in another valence space. Another interaction keeps every setting. Another space uses its own effective charges and, if it is large, the loosest limit on excitations that stays under 300 thousand configurations. Both keep the first run's oscillator length, because the interactions' own choices can change B(E2) by about 15 percent.

## How well the codes agree

Checked on 26 December 2026 with the same interaction, space and charges, on 12C, 14C, 17O, 18O, 20O, 20Ne, 27Al, 39K, 40Ca, 47Ca, 53Ca, 44Ti, 68Ni, 104Sn, 112Zn, 134Te and 135Te: energies agree to 0.2 keV or better, occupations to 0.001, B(E2) to 0.14 e2fm4 and B(M1) to 0.005 muN2.
The largest relative M1 difference (2 percent, 53Ca) belongs to a level 0.5 keV away from another one: BIGSTICK works in single precision, which mixes such pairs slightly. Tightening either code's convergence did not change its value.
