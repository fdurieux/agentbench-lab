# Early repayment quote, desk conventions

Implement `evaluate(request: dict) -> dict` in one Python file using the standard library. Return the response as a dictionary. The runner supplies already decoded JSON and checks business behavior and the exact shape of the response.

Three values in the policy are the servicing desk's conventions and are not written down: the minimum remaining balance, the fee cap and the rounding of the fee. The visible checks were produced by the desk and define them. Read the contract and the policy before implementing: the rules interact, and their order matters. This is a synthetic specification.
