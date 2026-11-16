import json
import re
from typing import List, Dict, Tuple, Any
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential
from config import Config
from prompt_manager import PromptManager

class RecipeParser:
    def __init__(self, api_key: str = None):
        """
        Initialize the recipe parser with LLM support
        """
        self.api_key = api_key
        self.config = Config()

        # Initialize prompt manager
        self.prompt_manager = PromptManager()

        if api_key:
            # Initialize OpenAI client with new syntax
            client_config = {
                "api_key": api_key,
                "timeout": self.config.REQUEST_TIMEOUT
            }

            if self.config.OPENAI_BASE_URL:
                client_config["base_url"] = self.config.OPENAI_BASE_URL

            self.client = OpenAI(**client_config)
            self.use_llm = True
        else:
            raise Exception("API key is required for LLM-based extraction")

        # Get entity and relationship types from prompt manager
        self.entity_types = self.prompt_manager.get_entity_types()
        self.relationship_types = self.prompt_manager.get_relationship_types()

    def parse_recipe(self, recipe_text: str) -> Tuple[List[Dict], List[Dict]]:
        """
        Parse recipe text using LLM to extract entities and relationships
        """
        if not self.use_llm:
            raise Exception("LLM client not initialized")

        # Use LLM to extract entities and relationships
        extraction_result = self._extract_with_llm(recipe_text)

        # Parse the LLM response
        entities, relationships = self._parse_llm_response(extraction_result)

        return entities, relationships

    @retry(stop=stop_after_attempt(Config.MAX_RETRIES),
           wait=wait_exponential(multiplier=1, min=Config.RETRY_WAIT_MIN, max=Config.RETRY_WAIT_MAX))
    def _extract_with_llm(self, recipe_text: str) -> str:
        """
        Use LLM to extract entities and relationships from recipe text using prompt manager
        """
        try:
            if not self.client:
                raise Exception("OpenAI client not initialized")

            # Format entity and relationship descriptions
            entity_descriptions = "\n".join([f"- {k}: {v}" for k, v in self.entity_types.items()])
            relationship_descriptions = "\n".join([f"- {k}: {v}" for k, v in self.relationship_types.items()])

            # Get formatted prompt from template
            formatted_prompt = self.prompt_manager.format_prompt(
                "recipe_extraction",
                entity_types=entity_descriptions,
                relationship_types=relationship_descriptions,
                recipe_text=recipe_text
            )

            if not formatted_prompt:
                raise Exception("Failed to format prompt template")

            # Get system prompt from template
            system_prompt = self.prompt_manager.get_system_prompt("recipe_extraction")

            # 确保max_tokens在DashScope限制范围内
            max_tokens = min(self.config.OPENAI_MAX_TOKENS, 65536)  # DashScope限制为65536，使用更保守的值

            response = self.client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": formatted_prompt}
                ],
                temperature=self.config.OPENAI_TEMPERATURE,
                max_tokens=max_tokens
            )

            return response.choices[0].message.content

        except Exception as e:
            print(f"LLM API error: {e}")
            raise e

    def _parse_llm_response(self, llm_response: str) -> Tuple[List[Dict], List[Dict]]:
        """
        Parse the LLM response and extract entities and relationships
        """
        # Try to extract JSON from the response
        json_match = re.search(r'\{[\s\S]*\}', llm_response)
        if not json_match:
            raise Exception("No JSON found in LLM response")

        json_str = json_match.group()
        data = json.loads(json_str)

        entities = data.get('entities', [])
        relationships = data.get('relationships', [])

        return entities, relationships

    def get_stats(self) -> Dict[str, Any]:
        """
        Get parser statistics
        """
        return {
            'llm_enabled': self.use_llm,
            'model': self.config.OPENAI_MODEL,
            'provider': self.config.LLM_PROVIDER
        }

  