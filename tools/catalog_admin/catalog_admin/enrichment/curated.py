"""Human-verified NPN research that complements the lookup-only LNHPD API.

Health Canada's public API can only retrieve a licence number that is
already known. These mappings bridge that gap for products whose NPN was
found on a manufacturer or Canadian supplier source and then verified
against the live LNHPD record. Matching remains strict: the exact Shopify
title and an expected vendor or product type must both match.
"""
from __future__ import annotations

from dataclasses import dataclass

from catalog_admin.models import ProductRecord
from catalog_admin.local_settings import supplier_note_key


@dataclass(frozen=True)
class CuratedNPN:
    npn: str
    expected_vendors: tuple[str, ...] = ()
    expected_product_types: tuple[str, ...] = ()

    def matches(self, product: ProductRecord) -> bool:
        return (
            product.vendor in self.expected_vendors
            or product.product_type in self.expected_product_types
        )


@dataclass(frozen=True)
class CuratedRegulatoryStatus:
    status: str
    note: str
    expected_vendors: tuple[str, ...] = ()
    expected_product_types: tuple[str, ...] = ()

    def matches(self, product: ProductRecord) -> bool:
        return (
            product.vendor in self.expected_vendors
            or product.product_type in self.expected_product_types
        )


UNYTII = "Unytii - Suppléments et Produits Naturels"
LIFT = "LIFT Nutrition"
OMMC = "Optimum Mind & Movement Collective"


CURATED_NPNS: dict[str, CuratedNPN] = {
    # ATP Lab
    "Neuro Prime": CuratedNPN("80035847", (UNYTII,), ("ATP Lab",)),
    "Mind Mag": CuratedNPN("80091599", (UNYTII,), ("ATP Lab",)),
    "Syner Sleep (formerly Optisom 3.0)": CuratedNPN("80086927", (UNYTII,), ("ATP Lab",)),
    "Cool Down": CuratedNPN("80106823", (UNYTII,), ("ATP Lab",)),
    "Myoprime": CuratedNPN("80079423", (UNYTII,), ("ATP Lab",)),
    "Trans-Resveratrol 99%": CuratedNPN("80033552", (UNYTII,), ("ATP Lab",)),
    "PreBioFib": CuratedNPN("80081236", (UNYTII,), ("ATP Lab",)),
    "Enzymatik Control": CuratedNPN("80073376", (UNYTII,), ("ATP Lab",)),
    "AdrenRGY AM": CuratedNPN("80093436", (UNYTII,), ("ATP Lab",)),
    "Alpha Jack": CuratedNPN("80086584", (UNYTII,), ("ATP Lab",)),
    "Estro Control": CuratedNPN("80078852", (UNYTII,), ("ATP Lab",)),
    "Vitamin D3 + K2": CuratedNPN("80066611", (UNYTII,), ("ATP Lab",)),
    "Inflam Control": CuratedNPN("80088414", (UNYTII,), ("ATP Lab",)),
    "Omega Pure": CuratedNPN("80071626", (LIFT, UNYTII)),
    "Omega-3 Triglyceride": CuratedNPN("80074664", (LIFT, UNYTII)),
    "Probio 7": CuratedNPN("80082245", (LIFT, UNYTII)),

    # XPN products imported through LIFT Nutrition. XPN publishes the NPN on
    # each matching manufacturer product page; the Shopify descriptions were
    # cross-checked against the manufacturer formulas before adding these.
    "Vitamin D3+K2": CuratedNPN("80075460", (LIFT,)),
    "Vitamin C 500 mg + Calcium": CuratedNPN("80051202", (LIFT,)),
    "Pro Joint Support": CuratedNPN("80060294", (LIFT,)),
    "Regen-X": CuratedNPN("80080948", (LIFT,)),
    "Corti Sleep": CuratedNPN("80078885", (LIFT,)),
    "Choline Inositol + NAC": CuratedNPN("80028110", (LIFT,)),
    "Magnesium Glycinate 500": CuratedNPN("80054308", (LIFT,)),
    "Corti Stab": CuratedNPN("80082043", (LIFT,)),
    "Opti Sleep": CuratedNPN("80077088", (LIFT,)),
    "Estro-X": CuratedNPN("80078943", (LIFT,)),
    "L-Citrulline": CuratedNPN("80076198", (LIFT,)),
    "Opti Vitamins": CuratedNPN("80083848", (LIFT,)),
    "20 Billion Probios": CuratedNPN("80074895", (LIFT,)),

    # Other Canadian products sold through LIFT. Exact label/formula matches
    # were established from manufacturer or Canadian supplier sources, then
    # verified against the current LNHPD licence record.
    "Ashwagandha KSM-66": CuratedNPN("80120388", (LIFT,)),
    "Omega-3 + Antioxidants": CuratedNPN("80085008", (LIFT,)),
    "Women's Multi 2.0": CuratedNPN("80118679", (LIFT,)),
    "Glycine": CuratedNPN("80061145", (LIFT,)),
    "Men's Multi 2.0": CuratedNPN("80118673", (LIFT,)),
    "Marine Collagen Complex": CuratedNPN("80139045", (LIFT,)),
    "Cortixia": CuratedNPN("80062945", (LIFT,)),
    "Creatine": CuratedNPN("80092995", (LIFT,)),
    "Creatine + Electrolytes": CuratedNPN("80145066", (LIFT,)),
    "Men's Multi": CuratedNPN("80105619", (LIFT,)),
    "Prenatal Multi": CuratedNPN("80106789", (LIFT,)),
    "EAA": CuratedNPN("80129923", (LIFT,)),
    "Beef Protein": CuratedNPN("80147267", (LIFT,)),
    "Electrolytes": CuratedNPN("80134821", (LIFT,)),

    # Metagenics
    "CoQ10 ST-100": CuratedNPN("80029759", (UNYTII,), ("Metagenics",)),
    "Bone Builder Extra Strength": CuratedNPN("80069791", (UNYTII,), ("Metagenics",)),
    "UltraFlora Spectrum Probiotic": CuratedNPN("80038256", (UNYTII,), ("Metagenics",)),
    "Glutagenics": CuratedNPN("80048577", (UNYTII,), ("Metagenics",)),
    "SpectraZyme Complete": CuratedNPN("80056248", (UNYTII,), ("Metagenics",)),
    "Phosphatidylserine": CuratedNPN("80099283", (UNYTII,), ("Metagenics",)),
    "Tran-Q Sleep": CuratedNPN("80124545", (UNYTII,), ("Metagenics",)),
    "SeroSyn": CuratedNPN("80046904", (UNYTII,), ("Metagenics",)),
    "NuSera": CuratedNPN("80050662", (UNYTII,), ("Metagenics",)),
    "Estrovera": CuratedNPN("80026945", (UNYTII,), ("Metagenics",)),
    "Creatine UP": CuratedNPN("80090654", (UNYTII,), ("Metagenics",)),
    "SPM Active": CuratedNPN("80091339", (UNYTII,), ("Metagenics",)),
    "Berberine GT": CuratedNPN("80105445", (UNYTII,), ("Metagenics",)),
    "UltraFlora Balance Probiotic": CuratedNPN("80011780", (UNYTII,), ("Metagenics",)),
    "UltraFlora Kids Probiotic": CuratedNPN("80046441", (UNYTII,), ("Metagenics",)),
    "Zinc Carnosine Complex (Zinlori 75)": CuratedNPN("80027057", (UNYTII,), ("Metagenics",)),
    "OmegaGenics Neuro 1000": CuratedNPN("80093423", (UNYTII,), ("Metagenics",)),
    "SPM Active One Daily": CuratedNPN("80136641", (UNYTII,), ("Metagenics",)),
    "MitoVive": CuratedNPN("80119406", (UNYTII,), ("Metagenics",)),
    "Myo-Inositol Plus (Cenitol)": CuratedNPN("80048406", (UNYTII,), ("Metagenics",)),
    "PhytoMulti Multivitamin Capsules": CuratedNPN(
        "80087963", (UNYTII,), ("Metagenics",)
    ),
    "UltraFlora Complete Women's Probiotic": CuratedNPN(
        "80136725", (UNYTII,), ("Metagenics",)
    ),
    "Ceralin Forte": CuratedNPN("80047901", (UNYTII,), ("Metagenics",)),

    # Metagenics products imported 2026-08-21. Every NPN below was found by
    # downloading Health Canada's full public LNHPD product-licence dataset
    # (https://health-products.canada.ca/api/natural-licences/productlicence/)
    # and matching Metagenics Inc./Metagenics Canada records against the
    # Shopify product name, then re-verified individually via lookup_by_npn
    # (medicinal ingredients and recommended-use text cross-checked against
    # the translated Shopify description). SulforaClear and Wellness
    # Essentials Brain Health each had two plausible active NPNs from the
    # bulk match alone; SulforaClear was resolved against the store's own
    # product label (broccoli sprout/floret 1 mg + seed 5 mg sulforaphane
    # glucosinolate, calcium 40 mg, phosphorus 31 mg -- matches 80135856
    # exactly, not 80073737), and Wellness Essentials Brain Health's NPN was
    # confirmed directly by the store owner.
    "SulforaClear": CuratedNPN("80135856", (UNYTII,), ("Metagenics",)),
    "Wellness Essentials Brain Health": CuratedNPN("80138177", (UNYTII,), ("Metagenics",)),
    "Vitamin E + Selenium (Formerly E-400 Selenium)": CuratedNPN("80002399", (UNYTII,), ("Metagenics",)),
    "FolaPro": CuratedNPN("80000549", (UNYTII,), ("Metagenics",)),
    "Black Cohosh Plus": CuratedNPN("80028947", (UNYTII,), ("Metagenics",)),
    "Indole-3-Carbinol (Formerly Meta I 3 C)": CuratedNPN("80039085", (UNYTII,), ("Metagenics",)),
    "Zinc A.G.": CuratedNPN("80000498", (UNYTII,), ("Metagenics",)),
    "SpectraZyme Betaine HCl + Pepsin (Formerly SpectraZyme METAGEST)": CuratedNPN(
        "80041688", (UNYTII,), ("Metagenics",)
    ),
    "SpectraZyme GLUTEN DIGEST": CuratedNPN("80068377", (UNYTII,), ("Metagenics",)),
    "Serenagen": CuratedNPN("80036469", (UNYTII,), ("Metagenics",)),
    "MetaKids DHA": CuratedNPN("80034997", (UNYTII,), ("Metagenics",)),
    "OsteoVantiv": CuratedNPN("80071711", (UNYTII,), ("Metagenics",)),
    "Thyrosol": CuratedNPN("80084486", (UNYTII,), ("Metagenics",)),
    "UltraGI Replenish": CuratedNPN("80120646", (UNYTII,), ("Metagenics",)),
    "Testralin": CuratedNPN("80050252", (UNYTII,), ("Metagenics",)),
    "Axis Endo": CuratedNPN("80104503", (UNYTII,), ("Metagenics",)),
    "MetaRelax": CuratedNPN("80071174", (UNYTII,), ("Metagenics",)),
    "BCAA Orange Mango Powder": CuratedNPN("80087717", (UNYTII,), ("Metagenics",)),
    "MetaKids D3 Liquid": CuratedNPN("80040695", (UNYTII,), ("Metagenics",)),
    "MetaKids Multivitamin (MetaKids Multi Soft Chew)": CuratedNPN(
        "80087265", (UNYTII,), ("Metagenics",)
    ),
    "UltraFlora Baby Probiotic (MetaKids Baby Probiotic)": CuratedNPN(
        "80060375", (UNYTII,), ("Metagenics",)
    ),
    "Magnesium L-Threonate (Formerly Mag L-Threonate)": CuratedNPN(
        "80093126", (UNYTII,), ("Metagenics",)
    ),
    "EstroFactors": CuratedNPN("80094355", (UNYTII,), ("Metagenics",)),
    "Soreness Relief": CuratedNPN("80143151", (UNYTII,), ("Metagenics",)),
    "L-Carnitine": CuratedNPN("80094490", (UNYTII,), ("Metagenics",)),
    "MetaSleep": CuratedNPN("80124671", (UNYTII,), ("Metagenics",)),
    "Immune Active": CuratedNPN("80109002", (UNYTII,), ("Metagenics",)),
    "Quercetin 500": CuratedNPN("80103952", (UNYTII,), ("Metagenics",)),
    "Concentrated Ultra Prostagen": CuratedNPN("80103590", (UNYTII,), ("Metagenics",)),

    # XYMOGEN products imported through Unytii. Every number below was read
    # from the exact Canadian product label or the current manufacturer page,
    # then cross-checked against the live LNHPD licence record and formula.
    # 80127011 (2023 formulation) superseded 80120425; verified against supplier panel 2026-11-24.
    "MemorAll": CuratedNPN("80127011", (UNYTII,), ("Xymogen",)),
    "Cortisolv": CuratedNPN("80139300", (UNYTII,), ("Xymogen",)),
    "Neu-Max": CuratedNPN("80064573", (UNYTII,), ("Xymogen",)),
    "Methyl Protect": CuratedNPN("80030245", (UNYTII,), ("Xymogen",)),
    "HistDAO": CuratedNPN("80135241", (UNYTII,), ("Xymogen",)),
    "GlutAloeMine": CuratedNPN("80069609", (UNYTII,), ("Xymogen",)),
    "Opti GHI Sugar and Stevia Free Vanilla Delight": CuratedNPN(
        "80061157", (UNYTII,), ("Xymogen",)
    ),
    "Opti-GHI Sugar- & Stevia-Free Vanilla Delight": CuratedNPN(
        "80061157", (UNYTII,), ("Xymogen",)
    ),
    "Probiotic 30B": CuratedNPN("80025689", (UNYTII,), ("Xymogen",)),
    "Saccharomycin DF": CuratedNPN("80025484", (UNYTII,), ("Xymogen",)),
    "CurcuPlex-95": CuratedNPN("80067633", (UNYTII,), ("Xymogen",)),
    "SynovX Protect": CuratedNPN("80109914", (UNYTII,), ("Xymogen",)),
    "S-Acetyl Glutathione": CuratedNPN("80078405", (UNYTII,), ("Xymogen",)),
    "Glucoraphanin Plus Myrosinase": CuratedNPN(
        "80138158", (UNYTII,), ("Xymogen",)
    ),
    "Antioxidant Activator 30 Capsules (Nrf2 Gene-R8)": CuratedNPN(
        "80100604", (UNYTII,), ("Xymogen",)
    ),
    "Antioxidant Activator (formerly Nrf2 Gene-R8)": CuratedNPN(
        "80100604", (UNYTII,), ("Xymogen",)
    ),
    "CoQmax Ubiquinol": CuratedNPN("80056626", (UNYTII,), ("Xymogen",)),
    "Resveratin Plus": CuratedNPN("80042024", (UNYTII,), ("Xymogen",)),
    "L-Theanine": CuratedNPN("80058223", (UNYTII,), ("Xymogen",)),
    "RelaxMax": CuratedNPN("80039954", (UNYTII,), ("Xymogen",)),
    "5-MTHF": CuratedNPN("80041672", (UNYTII,), ("Xymogen",)),
    "ActivNutrients": CuratedNPN("80117021", (UNYTII,), ("Xymogen",)),
    "NAC": CuratedNPN("80058227", (UNYTII,), ("Xymogen",)),
    "B Activ": CuratedNPN("80032793", (UNYTII,), ("Xymogen",)),
    "Omega MonoPure 1300 EC": CuratedNPN("80071287", (UNYTII,), ("Xymogen",)),
    "Xcellent C": CuratedNPN("80058251", (UNYTII,), ("Xymogen",)),
    "OptiFiber": CuratedNPN("80079338", (UNYTII,), ("Xymogen",)),
    "GastrAid": CuratedNPN("80123892", (UNYTII,), ("Xymogen",)),
    "XymoZyme": CuratedNPN("80069969", (UNYTII,), ("Xymogen",)),
    "Probiotic 100B": CuratedNPN("80025685", (UNYTII,), ("Xymogen",)),
    "Active Sustain": CuratedNPN("80038058", (UNYTII,), ("Xymogen",)),
    "Liver Protect": CuratedNPN("80065639", (UNYTII,), ("Xymogen",)),
    "Magnesium Citrate": CuratedNPN("80059509", (UNYTII,), ("Xymogen",)),
    "Glycinate de fer": CuratedNPN("80025296", (UNYTII,), ("Xymogen",)),
    "Iron Glycinate": CuratedNPN("80025296", (UNYTII,), ("Xymogen",)),

    # Eversio Wellness products imported through Unytii. NPNs were read from
    # the exact Canadian front labels and confirmed against the live LNHPD.
    "Lion's Mane (FOCUS Now)": CuratedNPN(
        "80108580", (UNYTII,), ("Eversio Wellness",)
    ),
    "Turkey Tail (DEFEND Now)": CuratedNPN(
        "80108579", (UNYTII,), ("Eversio Wellness",)
    ),
    "Cordyceps (ENERGIZE Now)": CuratedNPN(
        "80108578", (UNYTII,), ("Eversio Wellness",)
    ),
    "4 Mushroom Blend (BALANCE Blend)": CuratedNPN(
        "80117369", (UNYTII,), ("Eversio Wellness",)
    ),
    "4 Mushroom Blend (The Balance Blend)": CuratedNPN(
        "80117369", (UNYTII,), ("Eversio Wellness",)
    ),
    "5 Mushroom Blend": CuratedNPN(
        "80139417", (UNYTII,), ("Eversio Wellness",)
    ),
    "5 Mushroom Blend (The Metabolic Blend)": CuratedNPN(
        "80139417", (UNYTII,), ("Eversio Wellness",)
    ),
    "Maitake - Extrait 8:1": CuratedNPN(
        "80141116", (UNYTII,), ("Eversio Wellness",)
    ),
    "Maitake - 8:1 Extract": CuratedNPN(
        "80141116", (UNYTII,), ("Eversio Wellness",)
    ),
    "Reishi (CHILL Now)": CuratedNPN(
        "80108581", (UNYTII,), ("Eversio Wellness",)
    ),
    "Chaga (PROTECT Now)": CuratedNPN(
        "80116268", (UNYTII,), ("Eversio Wellness",)
    ),
    "3 Mushroom Blend (Avant AWAKEN Blend)": CuratedNPN(
        "80127390", (UNYTII,), ("Eversio Wellness",)
    ),
    "3 Mushroom Blend (The Awaken Blend)": CuratedNPN(
        "80127390", (UNYTII,), ("Eversio Wellness",)
    ),

    # HD Muscle
    "Sleep HD": CuratedNPN("80110343", (LIFT,)),
    "Intra HD": CuratedNPN("80107885", (LIFT,)),
    "Vita HD": CuratedNPN("80108769", (LIFT,)),
    "Pre HD Ultra": CuratedNPN("80108311", (LIFT,)),

    # OMMC topical products. The NPN is visible on the exact product label;
    # each formula was also checked against the live LNHPD licence record.
    "Optimum Relief Cream": CuratedNPN("80133102", (OMMC,)),
    "Motion Medicine": CuratedNPN("80044507", (OMMC,)),
    "Motion Medicine - 500g": CuratedNPN("80044507", (OMMC,)),

    # Younited Wellness
    "Gluco Support": CuratedNPN("80127122", (UNYTII,), ("Younited Wellness",)),
    "NAC Plus": CuratedNPN("80124055", (UNYTII,), ("Younited Wellness",)),
    "NMN Complex Capsules": CuratedNPN("80126882", (UNYTII,), ("Younited Wellness",)),
    "MAG-O3 Daily Omega-3 Premium": CuratedNPN("80123170", (UNYTII,), ("Younited Wellness",)),
    "Energy Activator": CuratedNPN("80106722", (UNYTII,), ("Younited Wellness",)),
    "Active Multi - Men's Formula": CuratedNPN("80129930", (UNYTII,), ("Younited Wellness",)),
    "Active Multi - Women's Formula": CuratedNPN("80129929", (UNYTII,), ("Younited Wellness",)),
}


AMBIGUOUS_NOTES: dict[str, str] = {}

SUPPLIER_NOTE = (
    "Existing supplier information is preserved. The product is not Health-Canada-verified."
)

ELECTROLYTE_RECLASSIFICATION_NOTE = (
    "Health Canada reclassified sports electrolyte products from the Natural "
    "Health Product framework to the food regulatory framework. No NPN was "
    "found; this product is treated as food-classified rather than NHP-licensed."
)

US_SUPPLIER_DATA_NOTE = (
    "Official manufacturer information presents this as a U.S. dietary "
    "supplement or wellness product and does not establish an exact Canadian "
    "NPN for this SKU. Existing supplier data is preserved; it is not "
    "Health-Canada-verified."
)

UNVERIFIED_CANADIAN_STATUS_NOTE = (
    "Therapeutic or supplementation claims are present, but no exact Canadian "
    "NPN was visible on the supplied product labels or confirmed in the sources "
    "reviewed. Existing supplier information is preserved; it is not "
    "Health-Canada-verified."
)

CONVENTIONAL_FOOD_NOTE = (
    "Official manufacturer information presents this as a conventional food "
    "or beverage rather than an NHP with an exact Canadian NPN. Supplement "
    "regulatory enrichment is not applicable."
)

TOPICAL_PRODUCT_NOTE = (
    "This is a topical/external-use wellness product rather than an ingestible "
    "supplement SKU. Supplement regulatory enrichment is not applicable."
)

BUNDLE_NOTE = (
    "This is a mixed merchant bundle, not a single licensed NHP SKU. A single "
    "product-level NPN and supplement regulatory record are not applicable."
)


def _status(
    status: str,
    note: str,
    *vendors: str,
    product_types: tuple[str, ...] = (),
) -> CuratedRegulatoryStatus:
    return CuratedRegulatoryStatus(status, note, vendors, product_types)


# Exact-title classifications for products that should not be sent through an
# NPN lookup. These are deliberately supplier-scoped, just like CURATED_NPNS.
# Status strings mirror catalog_admin.enrichment.regulatory_matcher without
# importing it here (which would create a circular import through pipeline.py).
CURATED_REGULATORY_STATUSES: dict[str, CuratedRegulatoryStatus] = {
    # Conventional food/beverage, topical, and mixed-bundle products.
    "Greenhouse Glow Wellness Shot for Collagen": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, OMMC
    ),
    "Greenhouse Pick-Me-Up Wellness Shot For Energy": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, OMMC
    ),
    "Greenhouse Inside Job Wellness Shot for Digestion": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, OMMC
    ),
    "Greenhouse Fiery Ginger Wellness Shot for Immunity": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, OMMC
    ),
    "Greenhouse Detox Wellness Shot for Reset": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, OMMC
    ),
    "Calm Bundle 2": _status("Not applicable", BUNDLE_NOTE, OMMC),

    # Protein/collagen powders and bars presented by their manufacturers as
    # foods, not as Canadian NHP licence-bearing products.
    "Pro HD": _status("Not applicable", CONVENTIONAL_FOOD_NOTE, LIFT),
    "Carb HD": _status("Not applicable", CONVENTIONAL_FOOD_NOTE, LIFT),
    "All-in Superfood": _status("Not applicable", CONVENTIONAL_FOOD_NOTE, UNYTII),
    "All-in-One Plant Protein + Superfoods": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, UNYTII
    ),
    "Pure Bovine Collagen Peptides - Unflavoured": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, UNYTII
    ),
    "Collagen Protein Bars - Box of 12": _status(
        "Not applicable", CONVENTIONAL_FOOD_NOTE, UNYTII
    ),
}


def curated_npn_for(product: ProductRecord) -> str | None:
    match = CURATED_NPNS.get(product.title)
    if match is None or not match.matches(product):
        return None
    return match.npn


def curated_status_for(product: ProductRecord) -> CuratedRegulatoryStatus | None:
    override = supplier_note_key(product.title, product.vendor)
    if override is not None:
        notes = {
            "manufacturer": US_SUPPLIER_DATA_NOTE,
            "review": UNVERIFIED_CANADIAN_STATUS_NOTE,
        }
        if override not in notes:
            raise ValueError("Invalid supplier exception in Atlas settings.")
        return _status("Supplier data only", notes[override], product.vendor)
    match = CURATED_REGULATORY_STATUSES.get(product.title)
    if match is None or not match.matches(product):
        return None
    return match
