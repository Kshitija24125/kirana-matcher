# Unseen set: har golden row ka reason

Brands sab made-up hain, `data/` ka koi brand nahi. Price compare hamesha A ki price vs B ki *selling* price par (MRP par nahi).

- **A001** → B003 MATCH, B: same brand, product, 500 ml ("500ML", bina space, uppercase); B ₹26 < A ₹27.
- **A002** → B016 MATCH, cheaper khaali: same product "1 Ltr", lekin B out of stock hai, isliye cheaper nahi. B008 "Meghna **Select**" lookalike brand hai, match nahi.
- **A003** → NO_MATCH: B014 "400 g x 2" multipack hai; single 400 g ZoomCart par hai hi nahi.
- **A004** → B011 MATCH, B: "DRNK" short form, "200ML"; price "rs 18 (MRP rs20)" mein selling 18 < 20. B020 "6 x 200 ml" multipack hai, match nahi.
- **A005** → NO_MATCH: B006 same brand, same 750ml, lekin flavour Mango hai, Litchi nahi.
- **A006** → B019 MATCH, SAME: "Msala" typo, brand bracket mein, "100GM"; ₹68 = ₹68. B013 Chicken Masala same size alag variant hai.
- **A007** → B022 MATCH, A: exact "Vindhya Mills"; A ₹32 < B ₹34. B004 "Vindhya" (chhota naam) alag listing hai: ek store same product do baar list nahi karega, aur sasta bhi hai, isliye use alag brand maana.
//B022 Vindhya Mills Sooji Rava 500 g bilkul exact hai, isliye MATCH wahi hai.
- **A008** → B010 REVIEW: "1 kg + 200 g free" asli mein 1.2 kg ka promo pack hai; kya ye wahi product hai, isse matcher tay nahi kar sakta, insaan check kare. Cheaper khaali kyunki ye confirmed match nahi hai.
- **A009** → B001 MATCH, B: "0.25 L" = 250 ml; price "rs 175 (MRP rs190)", selling 175 < 180.
- **A010** → NO_MATCH: sirf B015 "Pahadi Pure **Premium**" Wild Honey hai, jo alag product line hai (same brand + extra word).
- **A011** → B009 MATCH, SAME: "Bhujiya" spelling variant, brand bracket mein, "400GM"; ₹105 = ₹105. B017 "Munchiez **Plus**" lookalike hai, sasta bhi hai, lekin match nahi.
- **A012** → NO_MATCH: B002 "Combo of 2" aur B023 "Pack of 3" ("Mitha" typo) dono multipacks; single 200 g nahi hai.
- **A013** → B005 MATCH, A: "12 N" = 12 pcs; A ₹96 < B ₹99. B021 White Eggs, same size par alag variant.
- **A014** → B012 MATCH, B: "DET. PWDR" = Detergent Powder, "1500 GM" = 1.5 kg; B ₹159 < A ₹165.
- **A015** → NO_MATCH: B018 "100 g x 4" multipack, B007 Sandal (alag variant), B024 75 g (alag size aur out of stock).

## Ek decision jo check karna
- A008 ko `REVIEW` diya hai. `eval/golden.csv` mein koi REVIEW row nahi hai, isliye ho sakta hai evaluate.py ise handle na kare. Agar aap ise "same product nahi" maanti hain to `NO_MATCH` (b_id khaali) kar dein.
