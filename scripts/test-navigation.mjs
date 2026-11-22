// One explicit navigation gesture, adapted to the current responsive layout.
export async function navigate(page, label) {
  await page.getByRole('button', {name: 'Atualizar dados', exact: true}).waitFor();
  const menu = page.getByRole('button', {name: 'Abrir menu', exact: true});
  if (await menu.isVisible()) await menu.click();
  await page.getByRole('button', {name: label, exact: true}).click();
}
