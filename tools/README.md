# Update data SKI (otomatis)

Sumber: Google Drive `SKI Cash Management Report` (id `1ttiPmXkKRbmmET4gIN_-7YtPR6E9A3AEz4MyEKBrwmk`).
Drive menolak ekspor xlsx (file terlalu besar), jadi ekspor sebagai ODS lalu konversi:

    soffice --headless --convert-to xlsx ski.ods
    python3 -I tools/update_data.py ski.xlsx index.html

Yang diganti: omzet, budget, saldo, cash, cash flow, schedule, laba rugi, neraca (LPK), CP + stempel "Diperbarui".
Tidak diubah: Piutang/Hutang, SO Related, Inventory, Sales Contribution, tema.
Jika sheet `data_schedule1` berisi `#ERROR!`, schedule lama dipertahankan.
