# UML Editor Guide (Common Tools)

This project includes UML in two editable formats so you can use common diagram tools.

## Included files
- `uml_component.puml` (PlantUML component diagram)
- `uml_sequence.mmd` (Mermaid sequence diagram)

## Option A: PlantUML (recommended for strict UML)
### Local/Online editors
- VS Code extension: **PlantUML**
- Online: PlantUML server/editor

### How to use
1. Open `uml_component.puml`.
2. Edit components/relations.
3. Export as PNG/SVG from your editor.

## Option B: Mermaid (quick editing)
### Editors
- Mermaid Live Editor
- draw.io / diagrams.net (Mermaid insert supported)
- VS Code Mermaid preview extensions

### How to use
1. Open `uml_sequence.mmd`.
2. Copy the content to Mermaid Live Editor.
3. Export PNG/SVG.

## If you want draw.io style architecture diagrams
- Open diagrams.net
- Create a blank diagram
- Recreate boxes from `HLSA_Architecture.md` section "High-Level Components"
- Use arrows from `uml_component.puml`

## Suggested deliverables
- `Architecture_Component.png`
- `Runtime_Sequence.png`
- `HLSA_Architecture.md` as textual documentation
