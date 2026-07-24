"""Backend package.

Enable the OS certificate trust store if `truststore` is available. On Windows machines
where antivirus/proxy software intercepts TLS with its own root certificate, Python's
bundled CA list rejects HuggingFace model downloads. truststore routes verification
through the Windows cert store, where that root actually lives. No-op if not installed.
"""
try:
    import truststore

    truststore.inject_into_ssl()
except Exception:  # noqa: BLE001
    pass
