# Repayment servicing module

Implement four functions in one Python file using the standard library: `evaluate(request: dict) -> dict`, `earliest_settlement(request: dict) -> dict`, `payoff(request: dict) -> dict` and `statement_line(request: dict) -> dict`. Each returns its response as a dictionary. The runner supplies already decoded JSON, calls each function on its own cases, and checks business behavior and the exact shape of each response.

The policy has one section per function and a shared calendar. The operations are independent of each other except for that calendar. Read the contract and the policy before implementing. This is a synthetic specification.
