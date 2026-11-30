# Vendored PESAGE licensing client SDK

`pesage_license_client/` is a **byte-identical copy** of `client_sdk/pesage_license_client` from
PESAGE Licensing Platform R2 (SDK version 1.1.1). Do not edit these files: all ERP-specific wiring lives in
`app/licensing/*.py`. To upgrade, replace the folder with the new SDK release and regenerate
`SDK_CHECKSUMS.sha256` (`sha256sum pesage_license_client/*.py`).

The SDK only needs `cryptography` and the Python standard library. It contains no private key.
