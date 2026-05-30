import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models.scenario import load_scenario
from scheduler.engine import optimize_schedule
from constraints.range_constraint import RangeConstraint
from constraints.route_constraint import RouteConstraint
from constraints.capacity_constraint import CapacityConstraint

def verify_all():
    print("=" * 70)
    print("             🔍 BUS SCHEDULER VERIFICATION REPORT")
    print("=" * 70)
    
    range_validator = RangeConstraint()
    route_validator = RouteConstraint()
    capacity_validator = CapacityConstraint()
    
    success = True
    
    scenarios = ["scenario1", "scenario2", "scenario3", "scenario4", "scenario5"]
    for sc_name in scenarios:
        print(f"\nEvaluating {sc_name}...")
        try:
            scenario = load_scenario(sc_name)
            plans, timelines, scores = optimize_schedule(scenario)
            
            # Verify constraints
            range_ok = True
            route_ok = True
            for bus_id, tl in timelines.items():
                if not range_validator.validate(scenario, bus_id, tl):
                    range_ok = False
                    print(f"  ❌ Range Constraint Failed for {bus_id}")
                if not route_validator.validate(scenario, bus_id, tl):
                    route_ok = False
                    print(f"  ❌ Route Constraint Failed for {bus_id}")
                    
            capacity_ok = capacity_validator.validate_all(scenario, timelines)
            if not capacity_ok:
                print("  ❌ Capacity Constraint Failed at one or more stations")
                
            constraints_passed = range_ok and route_ok and capacity_ok
            if constraints_passed:
                print("  ✅ All Hard Constraints Satisfied!")
                print(f"  🏆 Score - Total: {scores['total']:.2f} | Ind Wait: {scores['individual']:.1f} | Op Var: {scores['operator']:.2f} | Net Time: {scores['overall']:.1f}")
            else:
                success = False
                
        except Exception as e:
            print(f"  💥 Error processing scenario: {e}")
            success = False
            
    print("\n" + "=" * 70)
    if success:
        print("🎉 SUCCESS: All 5 scenarios scheduled and verified with ZERO violations!")
    else:
        print("❌ FAILURE: Constraints violated or errors occurred during verification.")
    print("=" * 70)

if __name__ == "__main__":
    verify_all()
