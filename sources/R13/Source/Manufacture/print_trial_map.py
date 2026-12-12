"""Trace each original R13 engineering-candidate trial STL to the released replacement."""
import argparse,csv,hashlib,json
from pathlib import Path
from zipfile import ZipFile

def mapping(candidate,release):
    rows=[]
    with ZipFile(candidate) as z:
        names=[n for n in z.namelist() if n.startswith('fit_tests/') and n.endswith('.stl')]
        assert len(names)==17
        for n in names:
            f=Path(n).name
            if f.startswith('R12_Sill_Cab'):
                use='Fit_sill/Registered_sill_A_PlusY.stl'
                action='Superseded by assembled-datum R13 pair; R12 comparison remains in the original pack.'
            elif 'Sill_Cab_' in f or f.startswith('R12_Bonnet_'):
                end='A' if '_A_' in f else 'B';role='Cab' if 'Sill_Cab_' in f else 'Bonnet'
                use=f'Fit_sill/Sill_{end}_{role}.stl'
                action='Regenerated individual fragment from the released assembly object; four registered corner specimens supplied alongside.'
            elif 'Driver_Window_PET' in f or 'Front_Centre_PET' in f:
                pane='MinusY_Driver' if 'Driver' in f else 'Front_Centre'
                use='PET_templates/Film_A_'+pane+'.stl'
                action='Regenerated dimensional reference plus full-scale true-plane PET cutting outlines.'
            elif 'Front_Centre_Glazing_Seat' in f:
                use='Fit_glazing/Glazing_Seat_A_Front_Centre.stl'
                action='Final cab aperture with its surrounding wall. Matching driver-side sample also supplied.'
            elif 'Key_Male' in f:
                use='Fit_bonnet/Lock_tongue_2000x1400um.stl'
                action='Three identical 2 x 1 mm trials replaced by a single 2 x 1.4 mm tongue matching the final section.'
            elif 'Key_Receptacle' in f:
                t=f.split('_')[-1]
                use='Fit_bonnet/Lock_gauge_total_'+t
                action='Resized to the final 2 x 1.4 mm tongue; named tolerance is total width and total height clearance.'
            elif 'PET_025_SeatGauge' in f:
                t=f.split('_')[-1]
                use='Fit_glazing/PET_flat_gauge_'+t
                action='Bench gauge regenerated and reoriented rebate-up for the 9 x 5 x 0.25 mm sheet blank.'
            else:raise ValueError(n)
            assert (release/use).is_file(),use
            rows.append([f, hashlib.sha256(z.read(n)).hexdigest(),use,hashlib.sha256((release/use).read_bytes()).hexdigest(),action])
    with (release/'Candidate_to_release_17_trials.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Candidate_STL','Candidate_SHA256','Final_replacement','Final_SHA256','Disposition']);w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('candidate',type=Path);p.add_argument('release',type=Path);a=p.parse_args();mapping(a.candidate,a.release)
