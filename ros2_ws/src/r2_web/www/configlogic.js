// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Setup's one card layout, as pure logic: which fields are basic (shown) and which advanced (folded),
// and the action bar's fixed order (design 2026-12-19, 7.4 and 7.5).

/** The action bar, always in this order: View or Test, Defaults, "● n unsaved changes", Save. */
export const ACTIONS = ['view', 'test', 'defaults', 'unsaved', 'save'];

/** fields split in two, each keeping its order: basic (key in basicKeys) and the rest. */
export function splitBasic(fields, basicKeys) {
  const b = new Set(basicKeys);
  return { basic: fields.filter((x) => b.has(x.key)), advanced: fields.filter((x) => !b.has(x.key)) };
}

/** The actions a card shows, in the bar's order; a card that saves also shows its unsaved count. */
export function actionOrder(actions) {
  return ACTIONS.filter((a) => (a === 'unsaved' ? !!actions.save : !!actions[a]));
}
