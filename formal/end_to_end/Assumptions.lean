-- Phase P10: Explicit End-to-End Assumptions & Trusted Computing Base Boundaries
-- Target: Lean 3.51.1 (core library only, ZERO sorry, ZERO admit).
-- Strictly separates machine-checked model theorems from silicon/physical assumptions.

namespace EndToEndAssumptions

structure system_assumptions (Prog State Env Bitstream : Type) :=
(well_formed         : Prog → Prop)
(compilation_success : Prog → Prop)
(resource_safe       : Prog → State → Prop)
(state_relation      : State → State → Prop)
(env_relation        : Env → Env → Prop)
(hardware_assumptions : Bitstream → Prop)

-- Explicit predicate enumerating physical-layer assumptions that CANNOT be
-- discharged purely inside a mathematical proof (voltage, temperature, clock, silicon).
structure physical_silicon_assumptions :=
(supply_voltage_in_spec : Prop)
(temperature_in_spec    : Prop)
(clock_27mhz_stable     : Prop)
(no_single_event_upset  : Prop)
(gowin_silicon_conforms : Prop)

def all_assumptions_hold {P S E B : Type}
  (A : system_assumptions P S E B) (p : P) (s s' : S) (e e' : E) (b : B) : Prop :=
A.well_formed p ∧
A.compilation_success p ∧
A.resource_safe p s ∧
A.state_relation s s' ∧
A.env_relation e e' ∧
A.hardware_assumptions b

theorem assumptions_extract_well_formed {P S E B : Type}
  (A : system_assumptions P S E B) (p : P) (s s' : S) (e e' : E) (b : B)
  (h : all_assumptions_hold A p s s' e e' b) :
  A.well_formed p :=
h.1

#print axioms assumptions_extract_well_formed

end EndToEndAssumptions
