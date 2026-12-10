/**
 * Wide tables sit in .fc-scroll boxes that scroll sideways on small screens.
 * Make each box reachable by keyboard and name it after its table's caption,
 * so keyboard and screen reader users can scroll it too.
 */
export function initScrollRegions(root: ParentNode = document): number {
  const boxes = root.querySelectorAll<HTMLElement>('.fc-scroll');
  boxes.forEach((box) => {
    const caption = box.querySelector('caption')?.textContent?.trim();
    box.setAttribute('tabindex', '0');
    box.setAttribute('role', 'region');
    box.setAttribute('aria-label', caption ? caption : 'Table');
  });
  return boxes.length;
}
