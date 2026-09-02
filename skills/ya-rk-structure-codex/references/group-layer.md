# Group layer: UnifiedAdGroup

The group decides who can see an ad. It does not own the campaign budget or
the creative's final destination.

## Main group object

| UI concept | API mapping | Structural rule |
|---|---|---|
| parent campaign | `AdGroup.CampaignId` | must identify a compatible UnifiedCampaign |
| group type | `AdGroup.UnifiedAdGroup` / type `UNIFIED_AD_GROUP` | type is selected at creation; check the current add schema because the type-specific object can be optional in some contracts |
| name | `AdGroup.Name` | operational label, not a durable external ID |
| regions | `AdGroup.RegionIds[]` | controls geographic eligibility; point/radius controls shown in UI do not have a confirmed 1:1 field in this object |
| display scenarios / new-audience controls | `UI` or conditional | do not invent a wire enum from UI copy |
| offer retargeting | type-specific conditional field | relevant only when feeds/offers and placements make it valid |
| tracking parameters | published but disputed for Unified groups | stage only behind a manual gate and verify with canary/readback |

Group-level promo, sitelinks, and callouts can act as inherited defaults in the
UI. Their observed state does not imply that `AdGroups.get` exposes a complete
API representation. Export both UI and child ad attachments before rollback.

## Autotargeting

Autotargeting is represented through the `Keywords` service by a special child
whose text is `---autotargeting`. Do not search only the AdGroups object.

Non-negotiable rules:

- every group serving on Search or Maps must retain enabled autotargeting with
  at least one selected category;
- a Networks-only campaign can fully disable autotargeting if other targeting
  conditions support the design;
- category selection and brand-mention selection combine with logical `AND`;
- categories inside their respective selection sets follow the current Yandex
  contract; never infer exact boolean logic from UI layout alone;
- the add-state of a new Unified group in Networks-only mode has been described
  inconsistently across official pages. Always read `Keywords.get` after add;
- do not mix legacy and current autotargeting payload shapes in one staged
  change.

The blueprint should record:

```json
{
  "enabled": true,
  "categories": ["TARGET"],
  "brand_options": ["WITH_BRAND"],
  "evidence": "keywords.get or explicit design input"
}
```

Names above are illustrative blueprint values, not a promise that the current
wire enums use those exact strings. Refresh the Keywords API page before
building a live payload.

## Keywords and negative phrases

- keywords live in `Keywords`, not inside the group object;
- keyword-local negative words, group negative phrases, and campaign negative
  phrases apply together;
- if a negative phrase is fully contained in the keyword, Yandex's documented
  exception can keep that keyword eligible; report this rather than assuming a
  simple global exclusion;
- Search and Networks use targeting logic differently, so one keyword/audience
  expression cannot be described as globally identical;
- clearing a nullable negative-phrase field can have method-specific semantics.
  Verify a single change and read it back before bulk clearing.

## Audiences, interests, and habits

Audience conditions can involve `AudienceTargets`, `RetargetingLists`,
segments, interests, habits, and UI-only controls. Preserve the type and source
of each condition.

High-level expression:

- on Search: `(keyword OR autotargeting) AND (segment 1 OR segment 2 ...)`;
- on Networks: segments are combined with other targeting conditions through
  `OR` according to the documented network behavior.

This expression describes eligibility, not auction priority. Confirm current
product rules for the specific condition type. A missing `RetargetingList.Type`
or other default must not be silently interpreted as the intended include or
exclude behavior.

## Group bid modifiers

Group modifiers are separate `BidModifiers` child objects. They can adjust
target economics for the group but do not create a private group budget.

Resolution rules:

1. normalize API percent to a coefficient;
2. for each modifier type, use the group version when it exists, otherwise the
   campaign version;
3. multiply coefficients for different applicable types;
4. retain applicability evidence for placement, device, audience, region, or
   other context.

Do not serialize UI-only modifiers such as weather/category-spend controls, or
unconfirmed Smart TV/video/SERP-layout switches, into guessed API fields. Mark
them `UI`, capture a UI snapshot if authorized, and require manual handling.

## Add, update, and get

- `add`: confirm parent type, region list, group type, and intended child
  targeting objects. Creation of the group alone does not prove children exist.
- create/update `Keywords`, `AudienceTargets`, `RetargetingLists`, and
  `BidModifiers` through their own services.
- `update`: distinguish omitted, `null`, empty, and explicit values; read all
  current children before replacing collections.
- `get`: request type-specific fields and follow pagination; then query every
  relevant child service and campaign placement settings.
- after mutation, recompute the effective URL block, targeting expression, and
  modifiers, and verify UI-only state separately.
