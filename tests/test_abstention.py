
from app.verification.abstention import AbstentionController


controller = AbstentionController()


# Test 1: No evidence retrieved
result = controller.should_abstain([], [
    {"verdict": "SUPPORTED"}
])
assert result["abstain"] is True
print("Test 1 passed: No evidence")


# Test 2: No verification results
result = controller.should_abstain(
    [{"chunk_id": "chunk_1"}],
    []
)
assert result["abstain"] is True
print("Test 2 passed: No verification results")


# Test 3: All claims supported
result = controller.should_abstain(
    [{"chunk_id": "chunk_1"}],
    [
        {"verdict": "SUPPORTED"},
        {"verdict": "SUPPORTED"}
    ]
)
assert result["abstain"] is False
print("Test 3 passed: All claims supported")


# Test 4: A contradicted claim
result = controller.should_abstain(
    [{"chunk_id": "chunk_1"}],
    [
        {"verdict": "SUPPORTED"},
        {"verdict": "CONTRADICTED"}
    ]
)
assert result["abstain"] is True
print("Test 4 passed: Contradicted claim")


# Test 5: Insufficient evidence
result = controller.should_abstain(
    [{"chunk_id": "chunk_1"}],
    [
        {"verdict": "SUPPORTED"},
        {"verdict": "NOT_ENOUGH_EVIDENCE"}
    ]
)
assert result["abstain"] is True
print("Test 5 passed: Insufficient evidence")


print("\nAll abstention tests passed!")
