"""query — the lazy (key, document) source over an IMMUTABLE CommitState.

A CommitState is a database at a fixed commit_id: frozen, content-addressed,
referentially transparent. The query is therefore lazy AND consistent — keys() and
get() see the same frozen snapshot, so a downstream islice/next pulls only what it needs
and nothing can change underneath.

Mutable sources (CommitMutableState, Database) are intentionally NOT accepted: their
store can change between keys() and get() — a document deleted in between would be
silently dropped — and there is no atomic snapshot at this layer. To query live state,
take a CommitState first (CommitState.state(commit_database, commit_id), the runtime's
atomic snapshot) and query that.
"""
from dsviper import CommitState


def query(state, attachment, *, key_pred=None, encoded=True):
    """A lazy generator of (key, document) over an immutable CommitState."""
    if not isinstance(state, CommitState):
        raise TypeError(
            "query(state, attachment): state must be an immutable CommitState (got {}). "
            "Snapshot a mutable source first — CommitState.state(commit_database, commit_id)."
            .format(type(state).__name__))
    return rows(state.attachment_getting(), attachment, key_pred=key_pred, encoded=encoded)


def rows(attachment_getting, attachment, *, key_pred=None, encoded=True):
    """The lazy generator over the frozen read surface, given an AttachmentGetting
    directly. query(CommitState) is the guarded entry point; rows() is the engine (and the
    seam where the laziness tests feed a fake getting with a get() counter).
    key_pred rejects a key BEFORE its get() (key-pushdown: zero get() on a rejected key);
    nil documents are skipped, the same shape as enumerate()."""
    for key in attachment_getting.keys(attachment):
        if key_pred is not None and not key_pred(key):
            continue
        document = attachment_getting.get(attachment, key)
        if not document.is_nil():
            yield key, document.unwrap(encoded=encoded)
