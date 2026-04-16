from pathlib import Path

p = Path("/app/er_pricing/views.py")
lines = p.read_text().splitlines(True)

# We will:
# - Remove any seed_route_inputs_for_run(run) call inside run_build
# - Reinsert it immediately AFTER: run = get_object_or_404(PricingRun, id=run_id)

new_lines = []
in_run_build = False
seed_inserted = False

for line in lines:
    # detect start of run_build
    if line.startswith("def run_build"):
        in_run_build = True
        seed_inserted = False

    if in_run_build:
        # Drop any existing seed calls in run_build (we'll add one in the correct place)
        if "seed_route_inputs_for_run(run)" in line:
            continue

        new_lines.append(line)

        # Insert immediately after run assignment
        if (not seed_inserted) and ("run = get_object_or_404(PricingRun, id=run_id)" in line):
            new_lines.append("    # Safety: ensure inputs exist for all fuels/routes (self-heal)\n")
            new_lines.append("    seed_route_inputs_for_run(run)\n")
            seed_inserted = True

        # detect end of function by the next top-level def (starts at column 0)
        # (run_build is top-level, so next "def " at col 0 ends it)
        if seed_inserted and line.startswith("def ") and not line.startswith("def run_build"):
            in_run_build = False
    else:
        new_lines.append(line)

p.write_text("".join(new_lines))
print("OK: Updated run_build to call seed_route_inputs_for_run(run) after run is assigned.")
