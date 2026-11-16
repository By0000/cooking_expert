import { useState } from 'react';
import type { ChangeEvent, ReactNode } from 'react';
import { Plus, Upload } from 'lucide-react';
import type { RecipeIngredient } from '../models/recipe';
import { formatIngredientForEditor, readRecipeFile, type ImportedRecipeFile } from '../services/recipeFileImport';
import { loadRecipes, recipeFromForm, saveRecipes, type StoredRecipe } from '../services/recipeStore';
import { Button, Modal } from './UI';

interface RecipeFormState {
  name: string;
  category: string;
  ingredients: string;
  steps: string;
}

export interface RecipeEntryControls {
  openCreate: () => void;
  openEdit: (recipe: StoredRecipe) => void;
  batchImportButton: ReactNode;
}

interface RecipeEntryPanelProps {
  children: (controls: RecipeEntryControls) => ReactNode;
  onSaved: (recipe: StoredRecipe, mode: 'create' | 'edit' | 'import') => void;
  onBatchImported: (imported: number, failed: number) => void;
}

const textList = (value: string) => value.split(/\r?\n/).map(item => item.trim()).filter(Boolean);

export function parseIngredientLine(line: string): RecipeIngredient {
  const amountLast = line.match(/^(.+?)\s+(\d+(?:\.\d+)?)\s*([^\s\d]*)$/);
  if (amountLast) return { name: amountLast[1].trim(), amount: amountLast[2], unit: amountLast[3], category: 'ingredient' };
  const amountFirst = line.match(/^(\d+(?:\.\d+)?)\s*([^\s\d]+)\s+(.+)$/);
  if (amountFirst) return { name: amountFirst[3].trim(), amount: amountFirst[1], unit: amountFirst[2], category: 'ingredient' };
  return { name: line, amount: '', unit: '', category: 'ingredient' };
}

export function RecipeEntryPanel({ children, onSaved, onBatchImported }: RecipeEntryPanelProps) {
  const [editorRecipe, setEditorRecipe] = useState<StoredRecipe | null | undefined>(undefined);

  const handleBatchImport = async (files: FileList | null) => {
    if (!files?.length) return;
    const imported: StoredRecipe[] = [];
    let failed = 0;
    for (const file of Array.from(files)) {
      try {
        const parsed = await readRecipeFile(file);
        imported.push(recipeFromForm({
          name: parsed.name,
          category: parsed.category,
          ingredients: parsed.ingredients,
          steps: parsed.steps,
          externalDishId: parsed.dishId,
        }));
      } catch {
        failed += 1;
      }
    }
    if (imported.length) {
      saveRecipes([...imported, ...loadRecipes()]);
      imported.forEach(recipe => onSaved(recipe, 'import'));
    }
    onBatchImported(imported.length, failed);
  };

  const controls: RecipeEntryControls = {
    openCreate: () => setEditorRecipe(null),
    openEdit: recipe => setEditorRecipe(recipe),
    batchImportButton: <label className="btn secondary batch-import-button"><Upload size={15} />批量导入<input type="file" accept=".json,.txt,application/json,text/plain" multiple onChange={(event: ChangeEvent<HTMLInputElement>) => { void handleBatchImport(event.target.files); event.currentTarget.value = ''; }} /></label>,
  };

  const submit = (form: RecipeFormState, imported?: Pick<ImportedRecipeFile, 'ingredients' | 'dishId'>) => {
    if (!form.name.trim()) return;
    const base = editorRecipe ?? undefined;
    const nextRecipe = recipeFromForm({
      name: form.name,
      category: form.category,
      ingredients: imported?.ingredients ?? textList(form.ingredients).map(parseIngredientLine),
      steps: textList(form.steps),
      externalDishId: imported?.dishId,
    }, base);
    const current = loadRecipes();
    saveRecipes(base
      ? current.map(item => item.id === base.id ? nextRecipe : item)
      : [nextRecipe, ...current]);
    setEditorRecipe(undefined);
    onSaved(nextRecipe, base ? 'edit' : 'create');
  };

  return <>
    {children(controls)}
    {editorRecipe !== undefined && <RecipeEditor
      key={editorRecipe?.id ?? 'new-recipe'}
      title={editorRecipe ? '编辑菜谱' : '新增菜谱'}
      recipe={editorRecipe ?? undefined}
      onClose={() => setEditorRecipe(undefined)}
      onSubmit={submit}
    />}
  </>;
}

function RecipeEditor({ title, recipe, onClose, onSubmit }: {
  title: string;
  recipe?: StoredRecipe;
  onClose: () => void;
  onSubmit: (form: RecipeFormState, imported?: Pick<ImportedRecipeFile, 'ingredients' | 'dishId'>) => void;
}) {
  const [form, setForm] = useState<RecipeFormState>(() => ({
    name: recipe?.name ?? '',
    category: recipe?.category ?? '',
    ingredients: recipe?.ingredients.map(item => item.name).join('\n') ?? '',
    steps: recipe?.steps.join('\n') ?? '',
  }));
  const [importedRecipe, setImportedRecipe] = useState<{ text: string; ingredients: RecipeIngredient[]; dishId?: string } | null>(null);
  const [importError, setImportError] = useState('');
  const [importedFile, setImportedFile] = useState('');
  const [importing, setImporting] = useState(false);
  const update = (key: keyof RecipeFormState, value: string) => setForm(current => ({ ...current, [key]: value }));
  const handleSubmit = () => onSubmit(form, importedRecipe ? {
    ingredients: importedRecipe.text === form.ingredients ? importedRecipe.ingredients : textList(form.ingredients).map(parseIngredientLine),
    dishId: importedRecipe.dishId,
  } : undefined);
  const importFile = async (file?: File) => {
    if (!file) return;
    setImportError('');
    setImporting(true);
    try {
      const imported = await readRecipeFile(file);
      const ingredientText = imported.ingredients.map(formatIngredientForEditor).join('\n');
      setForm({ name: imported.name, category: imported.category, ingredients: ingredientText, steps: imported.steps.join('\n') });
      setImportedRecipe({ text: ingredientText, ingredients: imported.ingredients, dishId: imported.dishId });
      setImportedFile(file.name);
    } catch (error) {
      setImportError(error instanceof Error ? error.message : '菜谱文件读取失败');
    } finally {
      setImporting(false);
    }
  };

  return <Modal title={title} onClose={onClose} footer={<><Button variant="secondary" onClick={onClose}>取消</Button><Button onClick={handleSubmit} disabled={!form.name.trim() || importing}>保存菜谱</Button></>}>
    <div className="recipe-editor-form">
      {!recipe && <div className="recipe-import-panel"><div><strong><Upload size={14} /> 从文件导入菜谱</strong><span>支持 JSON 或 TXT（最大 2 MB）；TXT 按“菜名、食材、步骤”分段。文件仅在本机读取，导入后可检查和编辑。</span>{importedFile && <small>已载入：{importedFile}</small>}{importError && <small className="recipe-import-error" role="alert">{importError}</small>}</div><label className="recipe-import-button"><Upload size={14} />{importing ? '读取中…' : '选择文件'}<input type="file" accept=".json,.txt,application/json,text/plain" disabled={importing} onChange={event => { void importFile(event.target.files?.[0]); event.currentTarget.value = ''; }} /></label></div>}
      <label>菜谱名称<input value={form.name} onChange={event => update('name', event.target.value)} placeholder="例如：麻婆豆腐" /></label>
      <label>分类<input value={form.category} onChange={event => update('category', event.target.value)} placeholder="例如：家常菜" /></label>
      <label>食材清单<small>每行一项，可填写名称、数量和单位</small><textarea value={form.ingredients} onChange={event => { update('ingredients', event.target.value); setImportedRecipe(current => current ? { ...current, text: '' } : current); }} rows={5} placeholder="豆腐\n牛肉末\n豆瓣酱" /></label>
      <label>烹饪步骤<small>每行一个步骤</small><textarea value={form.steps} onChange={event => update('steps', event.target.value)} rows={7} placeholder="准备食材\n加热锅具\n完成装盘" /></label>
    </div>
  </Modal>;
}
