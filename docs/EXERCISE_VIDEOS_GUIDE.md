# Exercise Demonstration Video Guide & Production Checklist

This guide specifies the demonstration videos needed for the clinical exercise library in the Gait Rehabilitation platform (Feature 06).

---

## 1. Video Technical Specifications

To ensure fast streaming, low latency, and cross-browser compatibility on web and mobile:

| Parameter | Specification | Recommendation / Notes |
|---|---|---|
| **Container / Codec** | MP4 (`H.264` / `AVC`, profile High) | Universal playback across Chrome, Edge, Safari, Firefox |
| **Audio** | AAC or Silent (No audio) | Keep silent or minimal clear voice instruction (<= 96 kbps) |
| **Resolution** | 1280x720 (720p) or 1920x1080 (1080p) | 720p preferred for low bandwidth (< 10 MB per clip) |
| **Aspect Ratio** | 16:9 Landscape | Fits standard responsive video container |
| **Frame Rate** | 24 fps or 30 fps | Constant frame rate (CFR) |
| **Bitrate** | 1.5 – 2.5 Mbps | Fast loading on patient mobile devices |
| **Target Duration** | 15 – 30 seconds | Demonstrates 2–3 clean repetitions with proper pacing |
| **Storage Path** | `frontend/public/videos/exercises/<slug>.mp4` | Served directly by Next.js at `/videos/exercises/<slug>.mp4` |

---

## 2. Filming Standards for Clinical Clarity

- **Clothing**: Form-fitting athletic clothing with contrasting colors against the background (e.g., dark pants against a light wall) so joint angles and limb positions are immediately obvious.
- **Lighting**: Even, diffuse lighting from the front/sides; avoid heavy backlighting or deep shadows on the feet and floor.
- **Support Equipment**: Sturdy chair, balance counter, or wall clearly visible where support is required.
- **Cadence & Form**: Emphasize controlled tempo, proper breathing, and safe joint alignment. Do not perform rushed or ballistic movements.

---

## 3. Required Exercise Videos (8 Default Library Items)

### 1. Standing Heel Raises
- **Slug**: `standing_heel_raises`
- **File Name**: `standing_heel_raises.mp4`
- **Target Area**: Ankle & Calf (Plantarflexors)
- **Primary View**: **Sagittal (Side View)**, showing full body from head to toes.
- **Movement to Capture**:
  - Patient stands upright with fingertips resting lightly on the back of a sturdy chair for balance.
  - Slowly rises onto the balls of both feet over 2 seconds.
  - Pauses for 1 second at full height (demonstrating maximal active plantarflexion).
  - Lowers heels smoothly over 3 seconds back to floor contact.
- **Key Visual Cue**: Avoid forward trunk lean; movement must be purely vertical ankle extension.

---

### 2. Seated Knee Flexion Heel Slides
- **Slug**: `seated_knee_flexion_slides`
- **File Name**: `seated_knee_flexion_slides.mp4`
- **Target Area**: Knee (Flexion Mobility)
- **Primary View**: **Sagittal / Side-Diagonal View** (approx 45° angle) showing the seated patient and floor.
- **Movement to Capture**:
  - Patient sits upright on a firm dining or clinic chair with thighs parallel to floor.
  - Smoothly slides one heel backward along the floor as far as comfortable without lifting the ischium.
  - Holds end-range knee flexion for 3–5 seconds.
  - Slides heel forward back to 90° starting position.
- **Key Visual Cue**: Foot maintains continuous floor contact throughout the slide.

---

### 3. Supported Standing Hamstring Curls
- **Slug**: `standing_hamstring_curls`
- **File Name**: `standing_hamstring_curls.mp4`
- **Target Area**: Knee (Hamstring Strength & Swing Clearance)
- **Primary View**: **Sagittal (Side View)**.
- **Movement to Capture**:
  - Patient stands upright facing a counter or chair back with both hands lightly resting.
  - Bends one knee backward, bringing the heel toward the buttock to ~90°+ flexion.
  - Pauses briefly at the top (1 second).
  - Lowers foot slowly with control back to the ground.
- **Key Visual Cue**: Thighs remain parallel; hip does not flex forward during knee flexion.

---

### 4. Controlled Lateral & Forward Weight Shifts
- **Slug**: `weight_shift_stepping`
- **File Name**: `weight_shift_stepping.mp4`
- **Target Area**: Balance & Gait Symmetry (Bilateral Loading)
- **Primary View**: **Frontal (Anterior View)**.
- **Movement to Capture**:
  - Patient stands with feet hip-width apart near a balance support.
  - Smoothly transfers body weight onto the left leg for 3 seconds (pelvis shifts laterally, loading the stance limb).
  - Smoothly transitions through center onto the right leg for 3 seconds.
- **Key Visual Cue**: Trunk remains upright; avoid lateral trunk bending (compensatory Trendelenburg lean).

---

### 5. Supported Tandem Stance Balance
- **Slug**: `tandem_stance_balance`
- **File Name**: `tandem_stance_balance.mp4`
- **Target Area**: Balance & Postural Stability
- **Primary View**: **Front-Diagonal View (30° angle)** so both feet and stance alignment are clearly visible.
- **Movement to Capture**:
  - Patient stands next to a wall or counter.
  - Places one foot directly in front of the other (heel of front foot touching toes of back foot).
  - Maintains upright, steady posture for 10–15 seconds with fingertips hovering close to support.
- **Key Visual Cue**: Eyes looking forward; stable ankles without excessive foot rolling or balance flailing.

---

### 6. Supported Single-Leg Stance
- **Slug**: `single_leg_supported_balance`
- **File Name**: `single_leg_supported_balance.mp4`
- **Target Area**: Hip & Pelvic Stability (Abductor & Core Control)
- **Primary View**: **Frontal (Anterior View)**.
- **Movement to Capture**:
  - Patient stands tall next to a sturdy surface.
  - Lifts one foot 5–10 cm off the floor.
  - Holds single-leg balance for 10–15 seconds while maintaining level hips.
- **Key Visual Cue**: Pelvis remains level (horizontal); stance knee is soft (not hyperextended).

---

### 7. Paced Interval Walking
- **Slug**: `paced_interval_walking`
- **File Name**: `paced_interval_walking.mp4`
- **Target Area**: Gait Endurance & Cadence Consistency
- **Primary View**: **Sagittal (Side View)** along a walking corridor or treadmill.
- **Movement to Capture**:
  - Patient walks overground at a comfortable, steady cadence (approx 90–105 steps/min).
  - Demonstrates clear heel strike at initial contact and smooth roll-through to toe-off.
  - Demonstrates symmetrical arm swing and upright trunk posture.
- **Key Visual Cue**: Smooth, rhythmic stepping without halting or asymmetrical limp.

---

### 8. Standing Hip Abductor Side Steps
- **Slug**: `hip_abductor_side_steps`
- **File Name**: `hip_abductor_side_steps.mp4`
- **Target Area**: Hip & Pelvis (Gluteus Medius / Abductors)
- **Primary View**: **Frontal (Anterior View)**.
- **Movement to Capture**:
  - Patient stands facing a counter with knees slightly soft and feet hip-width apart.
  - Steps laterally with left foot, then follows with right foot to return to hip-width.
  - Demonstrates 4–5 steps to the left, pauses, and takes 4–5 steps back to the right.
- **Key Visual Cue**: Toes point straight forward throughout; do not externally rotate the hip or drag the trailing foot.

---

## 4. Deployment & Integration Checklist

When clips are recorded and approved:
1. [ ] Compress clips to H.264/MP4 using Handbrake or ffmpeg:
   ```bash
   ffmpeg -i raw_input.mov -c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -an -movflags +faststart frontend/public/videos/exercises/<slug>.mp4
   ```
2. [ ] Copy all 8 MP4 files to `frontend/public/videos/exercises/`.
3. [ ] Run the database migration script to update `demo_video_url` in the `exercises` table:
   ```sql
   UPDATE exercises SET demo_video_url = '/videos/exercises/' || slug || '.mp4';
   ```
4. [ ] Verify playback in the patient exercise modal at `http://localhost:3000/exercises`.
