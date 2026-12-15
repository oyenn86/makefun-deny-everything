# Analisis — Deny Everything (sesi builder pasca-buka, 15 Des 2026)

- Slug: `u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f`
- Bounty gratis terverifikasi via API sesi ini: `entryFeeUsd: null`,
  `acceptingSubmissions: true`, dibuka 15 Des 2026 07:01 WIB, deadline
  18 Des 2026 07:01 WIB, blind rounds 16/17/18 Des 07:01 WIB.
- Gate: program menulis `/output/entry.png`, PNG utuh 1024×1024, maks
  1 MiB; tie-break file lebih kecil menang, jadi PNG dijaga ramping
  (flat colour, ~55 KB).

## Penilaian terhadap 5 kriteria juri

1. **Subjek persis**: golden retriever besar di tengah, duduk bangga di
   gundukan fluff bantal sofa yang meledak, tenang pura-pura tidak terjadi
   apa-apa. Anjing mengisi mayoritas frame.
2. **Kejelasan komedi**: seat meledak kiri-kanan badan, pegas bantal
   nongol, chunk bantal masih melayang dengan jejak fluff, lukisan miring
   kena ledakan. Tanpa teks, lelucon terbaca dari thumbnail.
3. **Pesona ekspresif**: side-eye setengah terpejam menjauhi chunk, satu
   alis naik, smirk kecil, dagu terangkat, paw depan rapi sejajar —
   smug innocence dengan bukti fluff di kepala/telinga/hidung.
4. **Storytelling satu frame**: bantal sobek + fluff berserakan sampai
   karpet + posisi anjing di tengah reruntuhan menyiratkan pelaku dan
   penyangkalannya sekaligus.
5. **Craft kartun editorial**: bentuk bold, outline tinta konsisten,
   palet terbatas kontras tinggi (teal/oranye/golden/putih), staging
   simetris dengan satu chunk asimetris sebagai punchline.

## Implementasi

Murni stdlib Python: raster supersample 2×, fill poligon scanline, stroke
stamp lingkaran, downsample box, encoder PNG sendiri (zlib). Deterministik,
byte-identik antar-run, selesai dalam hitungan detik — aman di batas grader
60 detik / 512 MB dan tidak tergantung library gambar apa pun.
