# Layer planning for Live2D-oriented extraction

## Three real axes of layer growth (not padding)

1. **Semantic articulation** — independent movable units (L/R, joints, panels)
2. **Physics bundles** — hair locks/tips that need separate deformers
3. **Render overlays** — shadow_MUL / highlight_ADD / line_LINE clipped to parents

Production presets in-repo:

| Preset | Count | Content |
|--------|------:|---------|
| production standard | 80 | bilateral + joints + full eyes/mouth |
| production fine | 150 | + hair physics + light/shadow overlays |
| production detail | 250 | + fingers, coat panels, line art |
| witch semantic | 30 | character smoke-test set |

## Naming

- ASCII snake_case: `^[A-Za-z][A-Za-z0-9_]{0,63}$`
- Unique within plan
- Overlays: `{parent}_shadow_MUL`, `{parent}_highlight_ADD`, `{parent}_line_LINE`
- Viewer-relative L/R (character-left is viewer's right if facing camera — document pose)

## expected_components

**Must match the visible anchor**, not the author's wish.

```python
# after Pass A
n_comp = count_components(anchor_alpha)
part.expected_components = n_comp  # or split into n parts with 1 each
```

E009 failure mode: contract required 3 panels; anchor only had 2 connected components.

## Prefer split over multi-component completion

Bad: one `coat_lining` task completing all blue panels.  
Good: `coat_lining_panel_L`, `coat_lining_panel_R` each with `expected_components=1`.

## completion_radius

Legal hidden corridor = dilate(visible, radius). Default 96–121 px at ~800px canvas.
Too small → false outside rejects; too large → allows unrelated body invasion.

## z-order

Back-to-front: effect_back → hair_back → body → cloth → face internals → hair_front → hat → effect_front.
