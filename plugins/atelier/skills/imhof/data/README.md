# data

`ral-classic.csv` — RAL Classic (213 colours) as **sRGB approximations**: code, English name, hex.
Taken from [Dezzpil/RAL-JSON](https://github.com/Dezzpil/ral-json) (MIT licence, © 2014 Dezzpil; the licence text is `LICENSE-ral-json.txt` in this folder),
field `rgb_hex`. RAL® is a trademark of RAL gGmbH; these are not official values — screen
approximations differ between sources (in that same file a second set differs by up to ΔE_OK 0.11).
A match is therefore a hint to check against a physical fan deck or the publisher's documents, never
proof.

Pantone®, HKS®, NCS® and RAL Design data are proprietary and not bundled. `match_colors.py` reads
libraries you own (.gpl, .csv `name,hex`, .json `{name: hex}`, .ase with RGB entries).
