"""Write the workshop parts and fit-specimen index from the verified STL record."""
import csv
import json
from pathlib import Path
import sys


def write(root):
    model=json.loads((root/'Meshes_all.json').read_text())
    routes={'Resin_visible':'Fine resin','FDM_structural':'FDM','Fit_mechanism':'FDM, trial',
            'Fit_sill':'Fine resin, trial','Fit_bonnet':'Fine resin, trial','Fit_glazing':'Fine resin, trial',
            'PET_templates':'Cut from clear 0.25 mm PET'}
    with (root/'Parts_and_fit_trials.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['STL','Process','Native source or construction','Purpose','X mm','Y mm','Z mm',
                    'Facets','Volume mm3','SHA256'])
        for part in model['files']:
            w.writerow([part['file'],routes[part['folder']],part['source'],part['purpose'],
                        *(round(x,4) for x in part['mesh_size_mm']),part['facets'],
                        round(part['volume_mm3'],4),part['sha256']])


if __name__=='__main__':
    write(Path(sys.argv[1]))
