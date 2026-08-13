"""Manually-authored content overrides (SEO, tags, collections, occasional
description/title fixes) for the 89 priority products identified for this
enrichment pass. Keyed by exact Shopify product title.

Conventions:
- seo_title / seo_description: new values, or omitted if the product
  already had adequate SEO (rare in this priority set — most were blank).
- add_tags: tags to ADD to whatever already exists (never a replacement —
  diff.py computes the actual add/remove set against live tags).
- description_html: ONLY set when the existing description had a real
  problem (French, boilerplate, formatting junk) — omitted everywhere else
  to preserve good existing supplier copy.
- collections: full desired MANUAL collection list when a change is
  warranted — omitted when existing assignment is already sensible.
"""

OVERRIDES: dict[str, dict] = {
    # ---- ATP Lab (Unytii vendor) — tags/descriptions already excellent; SEO only ----
    "Neuro Prime": {
        "seo_title": "Neuro Prime Cognitive Support | ATP Lab | OMMC",
        "seo_description": "ATP Lab Neuro Prime — a Health Canada-licensed formula to help support focus, attention and healthy cognitive function.",
    },
    "Mind Mag": {
        "seo_title": "Mind Mag Magnesium L-Threonate | ATP Lab | OMMC",
        "seo_description": "Magnesium L-threonate formula from ATP Lab, licensed by Health Canada to help support cognitive function.",
    },
    "Syner Sleep (formerly Optisom 3.0)": {
        "seo_title": "Syner Sleep Extended-Release Melatonin | ATP Lab | OMMC",
        "seo_description": "Extended-release melatonin sleep formula from ATP Lab, Health Canada licensed to help reset your sleep-wake cycle.",
    },
    "Cool Down": {
        "seo_title": "Cool Down Stress & Recovery Formula | ATP Lab | OMMC",
        "seo_description": "ATP Lab's Cool Down helps the body transition out of high-output mode, supporting relaxation and post-training recovery.",
    },
    "Myoprime": {
        "seo_title": "Myoprime Advanced Creatine Formula | ATP Lab | OMMC",
        "seo_description": "ATP Lab's advanced creatine formula, Health Canada licensed to support ATP production, strength and high-intensity performance.",
    },
    "Trans-Resveratrol 99%": {
        "seo_title": "Trans-Resveratrol 99% Antioxidant | ATP Lab | OMMC",
        "seo_description": "High-purity trans-resveratrol from ATP Lab, providing antioxidant support against oxidative stress.",
    },
    "PreBioFib": {
        "seo_title": "PreBioFib Prebiotic Fibre | ATP Lab | OMMC",
        "seo_description": "ATP Lab's prebiotic fibre formula, Health Canada licensed to support digestive regularity and gut health.",
    },
    "Enzymatik Control": {
        "seo_title": "Enzymatik Control Digestive Enzymes | ATP Lab | OMMC",
        "seo_description": "A comprehensive digestive enzyme formula from ATP Lab to support protein digestion and nutrient assimilation.",
    },
    "AdrenRGY AM": {
        "seo_title": "AdrenRGY AM Morning Energy Formula | ATP Lab | OMMC",
        "seo_description": "ATP Lab's morning-focused formula for energy metabolism, immune support and cognitive function.",
    },
    "Alpha Jack": {
        "seo_title": "Alpha Jack Men's Health Formula | ATP Lab | OMMC",
        "seo_description": "ATP Lab's research-informed men's health formula, Health Canada licensed to support hormonal balance.",
    },
    "Estro Control": {
        "seo_title": "Estro Control Hormone Balance | ATP Lab | OMMC",
        "seo_description": "ATP Lab's targeted formula to support healthy estrogen metabolism and hormonal balance.",
    },
    "Vitamin D3 + K2": {
        "seo_title": "Vitamin D3 + K2 Bone Support | ATP Lab | OMMC",
        "seo_description": "Combined VegD3 and vitamin K2 MK-7 formula from ATP Lab to support healthy bones and teeth.",
    },
    "Inflam Control": {
        "seo_title": "Inflam Control Joint & Antioxidant Support | ATP Lab | OMMC",
        "seo_description": "ATP Lab's broad-spectrum antioxidant and enzyme formula to support a healthy inflammatory response and joint comfort.",
    },
    "Omega Pure": {
        "seo_title": "Omega Pure Triglyceride Omega-3 | ATP Lab | OMMC",
        "seo_description": "Exceptionally pure, concentrated triglyceride-form omega-3 from ATP Lab for cardiovascular and cognitive support.",
    },
    "Omega-3 Triglyceride": {
        "seo_title": "Omega-3 Triglyceride Concentrate | ATP Lab | OMMC",
        "seo_description": "Ultra-concentrated triglyceride-form omega-3 from ATP Lab, 4,650 mg omega-3 per 5 mL serving.",
    },
    "Probio 7": {
        "seo_title": "Probio 7 Probiotic (50 Billion CFU) | ATP Lab | OMMC",
        "seo_description": "ATP Lab's 50-billion-CFU probiotic to support intestinal flora and immune function.",
    },

    # ---- Metagenics (Unytii vendor) — tags/descriptions already excellent; SEO only ----
    "CoQ10 ST-100": {
        "seo_title": "Metagenics CoQ10 ST-100 | Cardiovascular Support | OMMC",
        "seo_description": "100 mg coenzyme Q10 with vitamin E from Metagenics, Health Canada licensed for cardiovascular and antioxidant support.",
    },
    "Bone Builder Extra Strength": {
        "seo_title": "Metagenics Bone Builder Extra Strength | OMMC",
        "seo_description": "Metagenics' extra-strength calcium formula, Health Canada licensed to help maintain healthy bones and teeth.",
    },
    "UltraFlora Spectrum Probiotic": {
        "seo_title": "Metagenics UltraFlora Spectrum Probiotic | OMMC",
        "seo_description": "Broad-spectrum, multi-strain Metagenics probiotic for daily gastrointestinal support and balanced gut flora.",
    },
    "Glutagenics": {
        "seo_title": "Metagenics Glutagenics GI Support Powder | OMMC",
        "seo_description": "Glutamine, DGL and aloe powder from Metagenics, Health Canada licensed to support gastrointestinal lining health.",
    },
    "SpectraZyme Complete": {
        "seo_title": "Metagenics SpectraZyme Complete Digestive Enzymes | OMMC",
        "seo_description": "Broad-spectrum digestive enzyme formula from Metagenics to support protein, fat and carbohydrate digestion.",
    },
    "Phosphatidylserine": {
        "seo_title": "Metagenics Phosphatidylserine | Cognitive Health | OMMC",
        "seo_description": "150 mg phosphatidylserine softgels from Metagenics, Health Canada licensed to support cognitive health and brain function.",
    },
    "Tran-Q Sleep": {
        "seo_title": "Metagenics Tran-Q Sleep | Melatonin-Free | OMMC",
        "seo_description": "Plant-based, melatonin-free sleep formula from Metagenics to calm nerves and promote relaxation.",
    },
    "SeroSyn": {
        "seo_title": "Metagenics SeroSyn Mood Support (5-HTP) | OMMC",
        "seo_description": "5-HTP, theanine and Panax ginseng formula from Metagenics to support healthy mood balance and relaxation.",
    },
    "NuSera": {
        "seo_title": "Metagenics NuSera Chewable Stress Support | OMMC",
        "seo_description": "Chewable milk-protein-hydrolysate formula from Metagenics to help temporarily reduce mild stress symptoms.",
    },
    "SPM Active": {
        "seo_title": "Metagenics SPM Active | Omega Recovery Support | OMMC",
        "seo_description": "Specialized omega-derived EPA/DHA formula from Metagenics for cardiovascular and recovery-focused wellness support.",
    },
    "Berberine GT": {
        "seo_title": "Metagenics Berberine GT (500mg) | OMMC",
        "seo_description": "High-potency berberine HCl formula from Metagenics to support healthy glucose and cholesterol metabolism.",
    },
    "Estrovera": {
        "seo_title": "Metagenics Estrovera | Menopause Support | OMMC",
        "seo_description": "Once-daily ERr 731 formula from Metagenics, Health Canada licensed to help relieve menopausal hot flashes.",
    },
    "Creatine UP": {
        "seo_title": "Metagenics Creatine UP | Strength & Recovery | OMMC",
        "seo_description": "Creatine, betaine and taurine sports-nutrition formula from Metagenics to support strength and lean muscle gains.",
    },

    # ---- HD Muscle (LIFT Nutrition vendor) — descriptions already good; SEO + tags ----
    "Sleep HD": {
        "seo_title": "SleepHD Premium Sleep Aid | HD Muscle | OMMC",
        "seo_description": "HD Muscle's SleepHD, Health Canada licensed, co-formulated to support restorative sleep and recovery for active adults.",
        "add_tags": ["sleep", "hd-muscle", "recovery"],
    },
    "Intra HD": {
        "seo_title": "IntraHD Intra-Workout EAA Formula | HD Muscle | OMMC",
        "seo_description": "HD Muscle's IntraHD intra-workout formula, Health Canada licensed to support muscular endurance and recovery.",
        "add_tags": ["eaa", "hd-muscle", "intra-workout"],
    },
    "Vita HD": {
        "seo_title": "VitaHD Athlete Multivitamin | HD Muscle | OMMC",
        "seo_description": "HD Muscle's precisely dosed multivitamin for athletes, Health Canada licensed with adaptogenic mushroom blend.",
        "add_tags": ["multivitamin", "hd-muscle"],
    },
    "Pro HD": {
        "seo_title": "ProHD 100% Grass-Fed Whey Isolate | HD Muscle | OMMC",
        "seo_description": "HD Muscle's ProHD — 100% grass-fed whey protein isolate, free from fillers and amino spiking.",
        "add_tags": ["protein", "whey-isolate", "hd-muscle"],
    },

    # ---- LIFT Nutrition (non-branded) — generic tags only; descriptions already good ----
    "Ashwagandha KSM-66": {
        "seo_title": "Ashwagandha KSM-66 Root Extract | OMMC",
        "seo_description": "KSM-66 ashwagandha root extract to support stress management, physical performance and mental focus.",
        "add_tags": ["ashwagandha", "adaptogen", "stress-support"],
    },
    "Vitamin D3+K2": {
        "seo_title": "Vitamin D3 + K2 Complex | OMMC",
        "seo_description": "Combined vitamin D3 and K2 formula to help prevent deficiencies and support healthy bone metabolism.",
        "add_tags": ["vitamin-d", "vitamin-k2", "bone-health"],
    },
    "Creatine + Electrolytes": {
        "seo_title": "Creatine + Electrolytes Blend | OMMC",
        "seo_description": "Creatine monohydrate combined with electrolytes to support strength, performance and hydration.",
        "add_tags": ["creatine", "electrolytes", "sports-nutrition"],
    },
    "Vitamin C 500 mg + Calcium": {
        "seo_title": "Vitamin C 500mg + Calcium | OMMC",
        "seo_description": "Vitamin C with slow-release calcium ascorbate for continued daily immune and antioxidant support.",
        "add_tags": ["vitamin-c", "calcium", "immunity"],
    },
    "Pro Joint Support": {
        "seo_title": "Pro Joint Support Formula | OMMC",
        "seo_description": "A joint-support formula designed to help relieve joint discomfort and support connective tissue integrity.",
        "add_tags": ["joint-health", "recovery"],
    },
    "Regen-X": {
        "seo_title": "Regen-X Digestive & Gut Support | OMMC",
        "seo_description": "A digestive-support formula designed to help support the stomach and digestive tract.",
        "add_tags": ["gut-health", "digestive-health"],
    },
    "Corti Sleep": {
        "seo_title": "Corti Sleep Therapeutic Sleep Formula | OMMC",
        "seo_description": "A therapeutic formula designed to support healthy sleep patterns.",
        "add_tags": ["sleep", "cortisol", "stress-support"],
    },
    "Choline Inositol + NAC": {
        "seo_title": "Choline Inositol + NAC Liver Support | OMMC",
        "seo_description": "A lipotropic formula with choline, inositol and NAC to support liver detoxification and fat metabolism.",
        "add_tags": ["liver-support", "detox", "nac"],
    },
    "Magnesium Glycinate 500": {
        "seo_title": "Magnesium Glycinate 500 | OMMC",
        "seo_description": "High-absorption magnesium glycinate to support muscle and nerve relaxation and bone health.",
        "add_tags": ["magnesium", "sleep", "muscle-recovery"],
    },
    "Corti Stab": {
        "seo_title": "Corti Stab Cortisol Support Formula | OMMC",
        "seo_description": "A therapeutic formula designed to help support healthy cortisol balance and stress management.",
        "add_tags": ["cortisol", "stress-support"],
    },
    "Beef Protein": {
        "seo_title": "Hydrolyzed Beef Protein Isolate | OMMC",
        "seo_description": "Dairy-free hydrolyzed grass-fed beef protein isolate for non-vegan protein supplementation.",
        "add_tags": ["protein", "dairy-free", "beef-protein"],
    },
    "Omega-3 + Antioxidants": {
        "seo_title": "Omega-3 + Antioxidants Fish Oil | OMMC",
        "seo_description": "A high-quality fish-oil formula providing EPA, DHA, vitamin D3 and E for cardiovascular support.",
        "add_tags": ["omega-3", "fish-oil", "antioxidants"],
    },
    "Opti Sleep": {
        "seo_title": "Opti Sleep Therapeutic Formula | OMMC",
        "seo_description": "A therapeutic sleep formula developed to support healthy, restorative sleep.",
        "add_tags": ["sleep", "recovery"],
    },
    "Estro-X": {
        "seo_title": "Estro-X Hormone Management Formula | OMMC",
        "seo_description": "A therapeutic formula designed to help support healthy estrogen metabolism and hormonal balance.",
        "add_tags": ["hormone-support", "womens-health"],
    },
    "Women's Multi 2.0": {
        "seo_title": "Women's Multi 2.0 Multivitamin | OMMC",
        "seo_description": "A comprehensive multivitamin designed to support women's daily nutritional needs and metabolism.",
        "add_tags": ["multivitamin", "womens-health"],
    },
    "L-Citrulline": {
        "seo_title": "L-Citrulline Amino Acid | OMMC",
        "seo_description": "A non-essential amino acid and arginine precursor supporting athletic performance.",
        "add_tags": ["amino-acids", "sports-nutrition"],
    },
    "Opti Vitamins": {
        "seo_title": "Opti Vitamins Daily Multivitamin | OMMC",
        "seo_description": "A daily multivitamin using active, readily absorbed forms of vitamins and minerals.",
        "add_tags": ["multivitamin", "general-wellness"],
    },
    "Glycine": {
        "seo_title": "Glycine Amino Acid Supplement | OMMC",
        "seo_description": "A naturally occurring amino acid supporting the body's healing and antioxidant processes.",
        "add_tags": ["amino-acids", "sleep"],
    },
    "Men's Multi": {
        "seo_title": "Men's Multi Gummies | 21 Micronutrients | OMMC",
        "seo_description": "A gummy multivitamin blend of 21 essential micronutrients to support men's daily health.",
        "add_tags": ["multivitamin", "mens-health"],
    },
    "Men's Multi 2.0": {
        "seo_title": "Men's Multi 2.0 Multivitamin | OMMC",
        "seo_description": "A multivitamin formula with green-food concentrates and antioxidant support for men.",
        "add_tags": ["multivitamin", "mens-health"],
    },
    "Marine Collagen Complex": {
        "seo_title": "Marine Collagen + Hyaluronic Acid Complex | OMMC",
        "seo_description": "Marine collagen with hyaluronic acid, vitamin C and biotin for skin and beauty support.",
        "add_tags": ["collagen", "skin-health", "beauty"],
    },
    "Electrolytes": {
        "seo_title": "Electrolyte Powder for Hydration | OMMC",
        "seo_description": "An electrolyte powder formulated to support fluid balance and physical performance.",
        "add_tags": ["electrolytes", "hydration", "sports-nutrition"],
    },
    "Prenatal Multi": {
        "seo_title": "Prenatal Multi Gummies | OMMC",
        "seo_description": "Complete prenatal gummies with 20 essential vitamins and minerals for nutritional support before, during and after pregnancy.",
        "add_tags": ["prenatal", "womens-health"],
    },
    "EAA": {
        "seo_title": "EAA Essential Amino Acids | OMMC",
        "seo_description": "A source of essential amino acids to support muscle growth and maintenance.",
        "add_tags": ["eaa", "amino-acids", "sports-nutrition"],
    },
    "Cortixia": {
        "seo_title": "Cortixia Stress & Cortisol Support | OMMC",
        "seo_description": "A natural supplement designed to help reduce cortisol and support balance and energy.",
        "add_tags": ["cortisol", "stress-support"],
    },
    "Creatine": {
        "seo_title": "Creatine Monohydrate | OMMC",
        "seo_description": "High-quality creatine monohydrate to support athletic performance and muscle mass.",
        "add_tags": ["creatine", "sports-nutrition"],
    },
    "20 Billion Probios": {
        "seo_title": "20 Billion Probios Probiotic | OMMC",
        "seo_description": "A daily probiotic providing 20 billion active cultures for gut health support.",
        "add_tags": ["probiotics", "gut-health"],
    },
    "Carb HD": {
        "seo_title": "CarbHD Low-Glycemic Carbohydrate Formula | OMMC",
        "seo_description": "A low-glycemic carbohydrate formula designed to support nutrient transport during training.",
        "add_tags": ["pre-workout", "sports-nutrition"],
    },
    "Pre HD Ultra": {
        "seo_title": "PreHD Ultra All-in-One Pre-Workout | OMMC",
        "seo_description": "A research-backed, fast-acting pre-workout formula for energy, focus and performance.",
        "add_tags": ["pre-workout", "sports-nutrition"],
    },

    # ---- NutraBio (High Definition Supplements vendor) — US-manufactured,
    # Supplier data only; existing supplier descriptions are informative and
    # preserved. Some flagged for Word-export formatting junk (fixed below).
    "NutraBio Creatine Monohydrate": {
        "seo_title": "NutraBio Creatine Monohydrate | OMMC",
        "seo_description": "99.98%-pure creatine monohydrate from NutraBio to support athletic performance.",
        "add_tags": ["creatine", "sports-nutrition"],
    },
    "NutraBio Ashwagandha KSM-66": {
        "seo_title": "NutraBio Ashwagandha KSM-66 | OMMC",
        "seo_description": "Standardized KSM-66 ashwagandha root extract from NutraBio for stress and performance support.",
        "add_tags": ["ashwagandha", "adaptogen", "stress-support"],
        "description_html": (
            "<p>NutraBio Ashwagandha KSM-66&reg; contains standardized root extract in capsule form.</p>"
            "<p><strong>Key features:</strong></p>"
            "<ul><li>Premium KSM-66&reg; ashwagandha root extract</li>"
            "<li>Standardized for consistent potency</li>"
            "<li>Supports stress management and physical performance</li></ul>"
        ),
    },
    "NutraBio L-Leucine Powder": {
        "seo_title": "NutraBio L-Leucine Powder | OMMC",
        "seo_description": "Pure fermented L-Leucine from NutraBio to support muscle protein synthesis and recovery.",
        "add_tags": ["amino-acids", "muscle-recovery"],
    },
    "NutraBio NAC (N-Acetyl-Cysteine) 90 Capsules": {
        "seo_title": "NutraBio NAC (N-Acetyl-Cysteine) | OMMC",
        "seo_description": "N-Acetyl-L-Cysteine from NutraBio to help support glutathione levels and antioxidant status.",
        "add_tags": ["nac", "antioxidants"],
    },
    "NutraBio Quercetin Advanced 90 Capsules": {
        "seo_title": "NutraBio Quercetin Advanced | OMMC",
        "seo_description": "A well-researched quercetin flavonoid formula from NutraBio to support athletic endurance and performance.",
        "add_tags": ["quercetin", "antioxidants"],
    },
    "NutraBio Deep Sleep": {
        "seo_title": "NutraBio Deep Sleep | Melatonin & Peptide Support | OMMC",
        "seo_description": "An advanced melatonin and peptide sleep formula from NutraBio to support rest and recovery.",
        "add_tags": ["sleep", "recovery"],
    },
    "Magnesium Glycinate": {
        "seo_title": "NutraBio Magnesium Glycinate | OMMC",
        "seo_description": "Highly bioavailable Albion magnesium bisglycinate from NutraBio to support relaxation and muscle function.",
        "add_tags": ["magnesium", "sleep"],
    },
    "Liposomal NAD+": {
        "seo_title": "NutraBio Liposomal NAD+ | OMMC",
        "seo_description": "A liposomal NAD+ formula from NutraBio designed to support cellular energy production.",
        "add_tags": ["nad", "cellular-health", "energy"],
    },
    "NutraBio Base Pre-Workout": {
        "seo_title": "NutraBio Base Pre-Workout | OMMC",
        "seo_description": "An everyday pre-workout from NutraBio for energy, focus, muscle pumps and hydration.",
        "add_tags": ["pre-workout", "sports-nutrition"],
    },
    "Mega Greens": {
        "seo_title": "NutraBio Mega Greens Superfood Blend | OMMC",
        "seo_description": "26 superfoods and adaptogenic mushrooms from NutraBio to support energy, immunity and digestion.",
        "add_tags": ["greens", "superfood", "immunity"],
    },
    "Mega Beets": {
        "seo_title": "NutraBio Mega Beets | Nitric Oxide Support | OMMC",
        "seo_description": "A beet-based superfood formula from NutraBio to support nitric oxide production and circulation.",
        "add_tags": ["beets", "circulation", "recovery"],
    },
    "NutraBio GABA (500mg)": {
        "seo_title": "NutraBio GABA 500mg | OMMC",
        "seo_description": "GABA from NutraBio, an amino acid that supports calming neurotransmitter activity.",
        "add_tags": ["gaba", "relaxation", "sleep"],
    },
    "NutraBio Berberine Advanced (200mg)": {
        "seo_title": "NutraBio Berberine Advanced | OMMC",
        "seo_description": "A berberine formula from NutraBio to support healthy blood sugar and metabolic health.",
        "add_tags": ["berberine", "metabolic-health"],
    },
    "NutraBio DHEA (100mg)": {
        "seo_title": "NutraBio DHEA 100mg | Hormone Support | OMMC",
        "seo_description": "A DHEA formula from NutraBio to support hormone balance.",
        "add_tags": ["hormone-support"],
    },
    "NutraBio Clear Whey Protein Isolate": {
        "seo_title": "NutraBio Clear Whey Protein Isolate | OMMC",
        "seo_description": "A light, fruity, fast-absorbing whey protein isolate from NutraBio to support muscle growth and recovery.",
        "add_tags": ["protein", "whey-isolate"],
    },
    "Natural Whey Protein Isolate": {
        "seo_title": "NutraBio Natural Whey Protein Isolate | OMMC",
        "seo_description": "A premium performance whey protein isolate from NutraBio for training and recovery.",
        "add_tags": ["protein", "whey-isolate"],
    },
    "NutraBio Tongkat Ali (LJ100) (200mg) 60 Capsules": {
        "seo_title": "NutraBio Tongkat Ali (LJ100) 200mg | OMMC",
        "seo_description": "High-quality Tongkat Ali root extract from NutraBio to complement a balanced, active lifestyle.",
        "add_tags": ["tongkat-ali", "mens-health"],
    },
    "NutraBio Libido": {
        "seo_title": "NutraBio Libido Vitality Formula | OMMC",
        "seo_description": "A hormone and vitality support formula from NutraBio for energy metabolism and overall wellness.",
        "add_tags": ["hormone-support", "mens-health"],
    },
    "NutraBio CoQ10 (200mg)": {
        "seo_title": "NutraBio CoQ10 200mg | OMMC",
        "seo_description": "A high-dose coenzyme Q10 antioxidant formula from NutraBio to support heart health and cellular energy.",
        "add_tags": ["coq10", "antioxidants", "heart-health"],
    },
    "NutraBio DIM with Calcium D-Glucarate": {
        "seo_title": "NutraBio DIM with Calcium D-Glucarate | OMMC",
        "seo_description": "A diindolylmethane (DIM) formula from NutraBio to support healthy estrogen metabolism.",
        "add_tags": ["hormone-support", "dim"],
    },
    "NutraBio Omega 3 Fish Oil": {
        "seo_title": "NutraBio Omega-3 Fish Oil | OMMC",
        "seo_description": "Purified fish oil from NutraBio providing essential omega-3 fatty acids for daily wellness.",
        "add_tags": ["omega-3", "fish-oil"],
    },

    # ---- Younited Wellness (Unytii vendor) — descriptions already good; tags + SEO ----
    "All-in Superfood": {
        "seo_title": "Younited All-in Superfood Blend | OMMC",
        "seo_description": "A daily blend of 54 organic vegetables, fruits, herbs and mushrooms from Younited Wellness.",
        "add_tags": ["superfood", "greens", "antioxidants"],
    },
    "All-in-One Plant Protein + Superfoods": {
        "seo_title": "Younited Plant Protein + Superfoods | OMMC",
        "seo_description": "21g complete plant protein with 53 organic superfoods from Younited Wellness.",
        "add_tags": ["protein", "plant-based", "superfood"],
    },
    "Energy Activator": {
        "seo_title": "Younited Energy Activator | Low-Caffeine Pre-Workout | OMMC",
        "seo_description": "A low-caffeine, plant-based energy formula from Younited Wellness for sustained performance without jitters.",
        "add_tags": ["energy", "pre-workout", "low-caffeine"],
    },

    # ---- OMMC private-label ----
    "Gut Friendly Hydration Electrolyte Drink Mix": {
        "add_tags": ["electrolytes", "hydration", "gut-health"],
    },
    "Motion Medicine - 500g": {
        "seo_title": "Motion Medicine Topical Pain Cream | OMMC",
        "seo_description": "A topical pain cream to help relieve muscle and joint pain and support tissue repair.",
        "add_tags": ["topical", "pain-relief", "muscle-recovery"],
        "collections": ["Topical Pain Relief", "Pain Relief & Recovery", "Shop All Products"],
    },
    "Creatine Gummies - Jar of 90 Gummies": {
        "seo_title": "Creatine Gummies | 1g Micronized Creatine | OMMC",
        "seo_description": "Creatine monohydrate gummies delivering 1g of micronized creatine per gummy — a convenient alternative to powders and pills.",
        "add_tags": ["creatine", "gummies", "sports-nutrition"],
    },
    "NAC Plus": {
        "seo_title": "Younited NAC Plus | Antioxidant & Liver Support | OMMC",
        "seo_description": "A comprehensive NAC-based formula from Younited Wellness for antioxidant, immune, respiratory and liver support.",
        "add_tags": ["nac", "antioxidants", "liver-support"],
    },
    "NMN Complex Capsules": {
        "seo_title": "Younited NMN Complex | Cellular Energy Support | OMMC",
        "seo_description": "A multi-ingredient NMN formula from Younited Wellness to support cellular energy and healthy aging.",
        "add_tags": ["nmn", "cellular-health", "longevity"],
    },
    "Gluco Support": {
        "seo_title": "Younited Gluco Support | Metabolic Formula | OMMC",
        "seo_description": "A berberine and alpha-lipoic-acid formula from Younited Wellness to support healthy blood-glucose metabolism.",
        "add_tags": ["berberine", "metabolic-health"],
    },
}
