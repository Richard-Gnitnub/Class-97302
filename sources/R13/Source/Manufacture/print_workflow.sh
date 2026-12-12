#!/bin/bash
set -eu
if [ "$#" -ne 6 ]; then
  echo "Usage: print_workflow.sh FREECAD_PYTHON MASTER CANDIDATE_ZIP OUTPUT SCRATCH BAMBU_CLI" >&2
  exit 2
fi
fc=$1
master=$2
candidate=$3
output=$4
scratch=$5
bambu=$6
source_dir=$(cd "$(dirname "$0")" && pwd)
profiles=${BAMBU_BBL_PROFILES:-/var/lib/flatpak/app/com.bambulab.BambuStudio/current/active/files/share/BambuStudio/profiles/BBL}
mkdir -p "$output" "$scratch" "$output/X1C/Layer_previews"
"$fc" -u "$source_dir/print_r13.py" "$master" "$output" --scope all
python3 - "$output/Meshes_all.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]));errors=[r['part'] for r in d['files'] if r.get('result')!='PASS']+d['errors']
if errors:raise ValueError(errors)
PY
python3 "$source_dir/print_trial_map.py" "$candidate" "$output"
python3 "$source_dir/print_pet_pdf.py" "$output/PET_templates"
python3 "$source_dir/print_plate.py" "$output" "$scratch/geometry"
python3 "$source_dir/print_slice.py" "$bambu" "$profiles" "$scratch/geometry" "$output/X1C" "$scratch/runs"
python3 "$source_dir/print_layers.py" "$scratch/runs" "$output/X1C/Layer_previews"
"$fc" -u "$source_dir/print_kernel_readback.py" "$output/End_and_trial_mesh_intersections.json" "$output"/Resin_visible/*.stl "$output"/FDM_structural/*.stl "$output"/Fit_*/*.stl "$output"/PET_templates/*.stl
"$fc" -u "$source_dir/print_surface_readback.py" "$master" "$output"
"$fc" -u "$source_dir/print_roll_witness.py" "$master" "$output"

python3 - "$output" <<'PYVERIFY'
from pathlib import Path
import json,sys
root=Path(sys.argv[1])
mesh=json.loads((root/'Meshes_all.json').read_text())
checks=json.loads((root/'End_and_trial_mesh_intersections.json').read_text())
assert {(v['part']+'.stl',v['sha256']) for v in mesh['files']} == {(v['stl'],v['sha256']) for v in checks}
for filename in ['End_and_trial_mesh_intersections.json','End_shell_mesh_surface_samples.json']:
    rows=json.loads((root/filename).read_text())
    if any(r.get('result')!='PASS' for r in rows): raise ValueError('Failed '+filename)
plates=json.loads((root/'X1C'/'X1C_plate_readback.json').read_text())
if any(p['slicer_error_lines'] or p['slicer_return_code'] or p['slicer_warning'] for p in plates):
    raise ValueError('Slicer diagnostics')
PYVERIFY
python3 "$source_dir/print_parts_index.py" "$output"
