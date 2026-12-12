"""Assemble the second sill regeneration check independently of the original volume gate."""
import json
import sys
from pathlib import Path

work, output = map(Path, sys.argv[1:])

def load(name):
    return json.loads((work / name).read_text())

capture = load('capture.json')
states = {row['condition']: row for row in capture['sequence']}
surfaces = load('surfaces.json')
for item in surfaces['sills'].values():
    item['cab_forward_extent_mm'] = item.pop('joint_plane_x_mm')
trims = load('trim-parameters.json')
axial = load('axial.json')
booleans = [load('comparison-' + end + '.json') for end in 'AB']
gk = {name: load('quadrature_' + name + '.json') for name in ('saved', 'trial1', 'restore1')}
start = states['saved']['R13RetainedCabA']
restored = states['restore1']['R13RetainedCabA']
sill_change = max(abs(x-y) for h, row in surfaces['sills']['saved']['sill_rows'].items()
                  for x, y in zip(row['step_mm'], surfaces['sills']['restore1']['sill_rows'][h]['step_mm']))
axial_change = max(abs(x['axial_gap_mm']-y['axial_gap_mm'])
                   for x, y in zip(axial['saved'], axial['restore1']))
pane_change = max(abs(v['clearance_mm']-surfaces['glazing']['restore1'][k]['clearance_mm'])
                  for k,v in surfaces['glazing']['saved'].items())
trim_ratio = max(row['sample_to_opposite_trim_max_mm']/min(row['stored_edge_tolerances_mm'])
                 for row in trims['flagged_edges'])
assert capture['source_unchanged'] and all(not state['state_errors'] for state in states.values())
for row in booleans:
    assert all(row['ordinary']) and row['restored_extended']=='PASS' and row['all_vertices_have_unique_partner']
    for k in ('saved_minus_restored','restored_minus_saved'):
        assert row[k]['face_count']==row[k]['solid_count']==row[k]['volume_mm3']==0
for end in 'AB':
    n='R13RetainedCab'+end
    assert states['restore1'][n]['topology']==states['saved'][n]['topology']==states['restore2'][n]['topology']
    for step in ('trial','restore'):
        assert states[step+'1'][n]['volume']==states[step+'2'][n]['volume']
assert all(len(rows)==8 and all(abs(row['axial_gap_mm']-.12)<1e-7 for row in rows) for rows in axial.values())
assert max(sill_change, axial_change, pane_change)<1e-7 and trim_ratio<1
assert all(vals['common_mm3']==0 for phase in surfaces['glazing'].values() for vals in phase.values())
parent=load('parent-trace.json')
summary={
    'first_default_native_restore_minus_saved_mm3':restored['volume']-start['volume'],
    'tight_adaptive_integral_restore_minus_saved_mm3':gk['restore1']['1e-11']['volume_mm3']-gk['saved']['1e-11']['volume_mm3'],
    'maximum_paired_vertex_displacement_mm':max(r['max_vertex_distance_mm'] for r in booleans),
    'maximum_trim_sample_to_opposite_edge_distance_mm':max(r['sample_to_opposite_trim_max_mm'] for r in trims['flagged_edges']),
    'maximum_trim_sample_fraction_of_stored_tolerance':trim_ratio,
    'largest_restored_sill_section_change_mm':sill_change,
    'largest_restored_axial_gap_change_mm':axial_change,
    'largest_restored_representative_pane_clearance_change_mm':pane_change,
    'geometric_regeneration':'PASS',
    'original_default_volume_fingerprint':'First return discrepancy retained in original verification record.'}
record={
   'master_sha256':capture['sha256'],'FreeCAD':capture['FreeCAD'],'OpenCASCADE':capture['OCCT'],
   'decision':'The 0.05 mm sill edit regenerates the nominal cab geometry in both ordered cycles within native tolerances.',
   'finding':'The two sill lofts and the cab trimmed on both sides return to their saved default volumes. Downstream intersected window-region trim curves regenerate with slightly different parameter values. The default volume integral amplifies this difference. Gauss–Kronrod integration leaves a small residual. The original and restored solids have equal topology counts and empty native Boolean differences in both directions.',
   'scope':'Both restored ends passed ordinary and extended checks. Detailed support surface, edge, glazing, transverse sill and axial measurements use End A. End B is its rigid 180-degree link. Point sampling is finite. The Boolean comparison uses native OCCT tolerances. Physical trials remain outstanding.',
   'procedures':{
      'capture':'Open saved master read-only in practice, recompute document and force fitted tips. Change the sill parameter from 0 to 0.05 to 0 mm twice. Close without saving and recompute the saved file hash.',
      'boolean':'Cut the two end solids in both directions, each against its own counterpart after the first round trip. Record face and solid counts in each result.',
      'surface':'Match the analytical face and edge types on one-to-one bounding boxes. Sample a 7 by 7 grid within each trimmed face domain. Very thin faces missed by this interior grid remain covered by bounds, edges, vertices and Boolean checks.',
      'edge':'Sample 11 normalised curve parameters per paired edge. Use an additional 13-point bidirectional geometric check on curves showing a parameter-space discrepancy greater than 1e-9 mm.',
      'interfaces':'Intersect native solids at eight heights along transverse rays at X=95.44 and 95.58 mm. Measure the physical 0.12 mm seam separately using eight axial lines. Check true minimum distance to four representative panes.',
      'volume':'The installed OCCT DRAW command vpropsgk measures closed shape mass using adaptive Gauss–Kronrod integration over B-spline knot spans. Four requested precisions are recorded with the error estimates returned by the kernel.'},
   'summary':summary,'native_edit_records':capture,'downstream_feature_trace':parent,
   'both_end_boolean_and_kernel_checks':booleans,'surface_and_interface_comparisons':surfaces,
   'four_changed_trim_parameterisations':trims,'axial_joint_mm':axial,'gauss_kronrod_mm3':gk}
output.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(summary,indent=2))
