def recall_at_k(retrieved_chunks, relevant_chunk_ids, k=5):
    """
    Measures the proportion of relevant chunks retrieved in top K.
    """
    if k <= 0:
        raise ValueError("K must be greater than zero")

    if not relevant_chunk_ids:
        raise ValueError("Relevant chunk IDs cannot be empty")

    retrieved_ids = {
        chunk["chunk_id"]
        for chunk in retrieved_chunks[:k]
    }

    relevant_retrieved = retrieved_ids.intersection(
        relevant_chunk_ids
    )

    return len(relevant_retrieved) / len(relevant_chunk_ids)


def precision_at_k(retrieved_chunks, relevant_chunk_ids, k=5):
    """
    Measures the proportion of top K retrieved chunks that are relevant.
    Uses K as the fixed denominator.
    """
    if k <= 0:
        raise ValueError("K must be greater than zero")

    retrieved_ids = [
        chunk["chunk_id"]
        for chunk in retrieved_chunks[:k]
    ]

    relevant_retrieved = sum(
        1 for chunk_id in retrieved_ids
        if chunk_id in relevant_chunk_ids
    )

    return relevant_retrieved / k


def mean_reciprocal_rank(retrieved_chunks, relevant_chunk_ids):
    """
    Measures how highly the first relevant chunk is ranked.
    """
    if not relevant_chunk_ids:
        raise ValueError("Relevant chunk IDs cannot be empty")

    for rank, chunk in enumerate(retrieved_chunks, start=1):
        if chunk["chunk_id"] in relevant_chunk_ids:
            return 1 / rank

    return 0.0
