# Character Bible — Lumen Lab 3D

## 1. Main Character: **Kip Lumen**

### Identity & Role
- **Character Name**: Kip Lumen
- **Role**: Curious field investigator and visual science demonstrator
- **Age Appearance**: Young adult, approximately 24 years old
- **Personality**: Alert, expressive, hands-on, skeptical of myths, visibly delighted by unexpected reveals

### Locked Physical Proportions
- **Total Height**: `1.74 m` (stylized-realistic 6.8 head-tall hero ratio)
- **Head Height**: `0.255 m`
- **Shoulder Width**: `0.42 m`
- **Torso Length**: `0.56 m`
- **Arm Length**: `0.68 m` (upper arm `0.31 m`, forearm `0.27 m`, hand `0.10 m`)
- **Leg Length**: `0.86 m` (thigh `0.43 m`, shin `0.43 m`)
- **Proportions Rule**: Never stretch limbs outside ±2% during standard non-impact poses.

### Head, Face & Eye Structure
- **Head Shape**: Soft rounded-square jaw with balanced brow ridge and approachable cheekbones
- **Facial Structure**: Expressive brow arc (`0.085 m` width), medium sculpted nose bridge, defined philtrum and clean expressive mouth rig
- **Eye Shape**: Large almond-round eyes (`0.036 m` wide, slightly tilted +4° at outer corner), crisp dark lashes, bright amber-hazel irises (`#C9822B`) with dark limbal ring and dual specular catchlights
- **Hair**: Short tousled dark-chestnut hair (`#3B261C`) with a single signature curved front-left cowlick tuft

### Skin Material (PBR Locked)
- **Skin Tone**: Warm olive-tan (`#D29B76`, linear RGB `[0.644, 0.328, 0.179]`)
- **Roughness**: `0.48`
- **Subsurface Weight**: `0.22` (warm peach subsurface radius `[1.0, 0.35, 0.2]`)
- **Coat / Specular**: `0.42` for realistic studio highlights without plastic sheen

### Clothing & Color Palette (Locked)
- **Outer Layer**: Sleeveless terracotta-amber quilted field vest (`#C95B34`, roughness `0.68`) with chest strap & zipper track (`#D4A34A`)
- **Base Layer**: Deep slate-teal ribbed turtleneck sweater (`#214E59`, roughness `0.78`)
- **Trousers**: Charcoal articulated utility trousers (`#272C33`, roughness `0.74`)
- **Footwear**: Espresso-brown laced workshop boots (`#3E271E`) with brushed brass buckles (`#C79A3B`, metallic `0.88`)
- **Distinguishing Features**:
  1. Signature **brass pocket magnifier** clipped to the left vest chest strap (`#D4A34A`)
  2. Single **front-left tousled hair cowlick tuft**
  3. **Amber-hazel irises** contrasting against the slate-teal turtleneck

### Facial Expressions Library
- `neutral`: Relaxed brow, subtle 4° mouth smile, attentive posture
- `curious`: Right brow raised `+0.012 m`, head tilted `6°`, slight lean forward
- `surprised`: Both brows raised `+0.020 m`, eyes widened `1.18x`, mouth open oval
- `concerned`: Inner brows pinched `-0.008 m`, slight frown, shoulders tucked
- `focused`: Slight brow squint, head forward, steady eye lock on prop
- `smiling`: Cheeks lifted, warm open smile, relaxed shoulders

### Motion & Acting Vocabulary
- **Walking Animation**: Confident 24-frame stride cycle (`1.15 m/s`), natural 8° pelvic counter-rotation, alternating arm swing
- **Running Animation**: Energetic 14-frame lean-forward sprint (`2.9 m/s`), elbows bent 95°
- **Speaking Animation**: Jaw/lip phoneme-timed oscillation (`±10°`) paired with subtle eyebrow accents every 0.8s
- **Hand Gestures**: Open-palm explainer sweep, index pointer tap toward 3D cutaways, two-hand scale framing
- **Emotional Reactions**: Startled step-back recoil, double-take head snap, relieved celebratory nod

---

## 2. Secondary Characters

### **Dr. Mira Solis** (`dr_mira_solis`)
- **Age Appearance**: Late 30s
- **Role**: Senior physicist / specialist consulted during technical escalation beats
- **Silhouette & Palette**: Crisp ivory lab coat (`#ECEAE4`), plum turtleneck (`#5A2A4A`), round titanium glasses, silver-streaked dark hair bun

### **Pip-Bot** (`pip_bot`)
- **Role**: Floating spherical holographic demonstrator drone (`0.22 m` diameter)
- **Silhouette & Palette**: Brushed ceramic white shell (`#E7ECEF`), cyan lens ring (`#33C3DF`), gimbal stabilizer fins

---

## 3. Consistency Rules
Never randomly change Kip Lumen's:
1. Facial geometry or eye color (`#C9822B`)
2. Signature terracotta vest + slate-teal turtleneck + charcoal trousers
3. Height (`1.74 m`) and head-to-body ratio (`6.8`)
4. Skin tone (`#D29B76`)
5. Distinguishing features (brass pocket magnifier & front-left cowlick)

All scenes must pass `characters/character_consistency.py` before final export.
