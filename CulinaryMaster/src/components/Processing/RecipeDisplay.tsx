import { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';

export interface DisplayRecipe {
  name: string;
  ingredients: string[];
  steps: string[];
  category?: string;
}

interface RecipeDisplayProps {
  recipe: DisplayRecipe;
  title: string;
  subtitle?: string;
  variant?: 'simple' | 'refined';
  collapsible?: boolean;
}

export function RecipeDisplay({ recipe, title, subtitle, variant = 'simple', collapsible = false }: RecipeDisplayProps) {
  const [expanded, setExpanded] = useState(true);
  return <section className={`processing-recipe processing-recipe-${variant}`}>
    <header><div><h3>{title}</h3>{subtitle && <p>{subtitle}</p>}</div>{collapsible && <button type="button" onClick={() => setExpanded(value => !value)} aria-label={expanded ? '收起菜谱' : '展开菜谱'}>{expanded ? <ChevronUp size={17} /> : <ChevronDown size={17} />}</button>}</header>
    {expanded && <div className="processing-recipe-body">
      <div className="processing-recipe-meta"><strong>{recipe.name}</strong>{recipe.category && <span>{recipe.category}</span>}</div>
      <div className="processing-recipe-columns"><div><h4>食材 <small>{recipe.ingredients.length}</small></h4><ul>{recipe.ingredients.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul></div><div><h4>步骤 <small>{recipe.steps.length}</small></h4><ol>{recipe.steps.map((step, index) => <li key={`${index}-${step}`}>{step}</li>)}</ol></div></div>
    </div>}
  </section>;
}
