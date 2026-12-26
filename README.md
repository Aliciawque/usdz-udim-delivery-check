# USDZ UDIM Delivery Check

Compare the **approved texture inventory** to the files inside a delivered USDZ.
Checking the source texture folder won't catch a tile left out of the final
package. Running a listing alone won't tell you which tiles should have been
there. Keep the manifest outside the export and author it from the approved
asset, not from the ZIP you are trying to verify.

Requires Python 3.10+; no dependencies.

    python usdz_udim_delivery_check.py delivery.usdz examples/manifest.json
    python -m unittest discover -s tests -v

For each required texture set, use an exact package-relative path with one
literal `<UDIM>` placeholder in its filename, and list its required tile IDs.
Use one group per map or path pattern. With the example manifest, leaving out
`textures/body/basecolor.1101.png` fails even when tiles 1001 and 1011 and all
the trim maps are present. Case is significant. Other directories or material
channels with the same tile number do not satisfy the requirement.
Extra non-required members are ignored. The JSON result lists any required
members missing, present only with different case, duplicated, empty, or not
regular files.

- Exit 0: all expected entries passed the inventory check.
- Exit 1: at least one expected entry failed the inventory check.
- Exit 2: invalid input or archive could not be opened.

This is a central-directory inventory check. It **doesn't** parse USD,
compute required tiles from UVs, resolve authored paths, read texture bytes,
verify CRCs, enforce USDZ alignment, or validate rendering. A file with the
right name and positive declared size is not proof of a valid image. Use
[OpenUSD package tools](https://openusd.org/release/toolset.html) and a target
viewer when those checks matter. The unit tests use synthetic ZIP member
lists to isolate the inventory behavior; they are not viewer fixtures.

MIT license.
