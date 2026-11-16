from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from recipe_parser import RecipeParser
from dag_builder import DAGBuilder
import json
import os
import logging
from pathlib import Path
from dotenv import load_dotenv
from config import Config
import uuid
from datetime import datetime

# backend/services/dag/ → backend/services/ → backend/ → project root
_SERVICE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = Path(_SERVICE_DIR).parent.parent.parent

# 优先加载项目根目录 .env，若不存在则回落到服务目录 .env
load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(override=False)

# DAG 图片输出目录（存放在项目共享 data/ 下）
DAG_IMAGES_DIR = PROJECT_ROOT / "data" / "outputs" / "dag_images"

# Configure logging
file_handler = logging.FileHandler(Config.LOG_FILE, encoding='utf-8')
stream_handler = logging.StreamHandler()
stream_handler.stream = open(1, 'w', encoding='utf-8', buffering=1)

logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        file_handler,
        stream_handler
    ]
)

logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Validate configuration
config_errors, config_warnings = Config.validate_config()
if config_errors:
    logger.error("Configuration errors:")
    for error in config_errors:
        logger.error(f"  - {error}")
    logger.error("Please check your .env file")

if config_warnings:
    logger.warning("Configuration warnings:")
    for warning in config_warnings:
        logger.warning(f"  - {warning}")
 
# Log configuration info
logger.info("🚀 Starting Recipe Analysis System")
logger.info(f"📊 LLM Provider: {Config.LLM_PROVIDER}")
logger.info(f"🤖 LLM Model: {Config.OPENAI_MODEL}")
logger.info(f"🔧 LLM Extraction Enabled: {Config.ENABLE_LLM_EXTRACTION}")
logger.info(f"📝 Validation Enabled: {Config.ENABLE_VALIDATION}")
logger.info(f"💾 Cost Tracking: {Config.ENABLE_COST_TRACKING}")

# Initialize parser and DAG builder
try:
    parser = RecipeParser(api_key=Config.OPENAI_API_KEY)
    logger.info("✅ Recipe parser initialized successfully")
except Exception as e:
    logger.error(f"❌ Failed to initialize recipe parser: {e}")
    parser = None

dag_builder = DAGBuilder()
logger.info("✅ DAG builder initialized successfully")

@app.route('/api/parse-recipe', methods=['POST'])
def parse_recipe():
    try:
        if not parser:
            return jsonify({'error': 'Recipe parser not initialized'}), 500

        data = request.json
        recipe_text = data.get('recipe_text', '')

        if not recipe_text:
            return jsonify({'error': 'Recipe text is required'}), 400

        logger.info(f"📄 Received recipe text: {len(recipe_text)} characters")

        # Parse the recipe and extract entities and relationships
        entities, relationships = parser.parse_recipe(recipe_text)

        logger.info(f"✅ Extraction completed: {len(entities)} entities, {len(relationships)} relationships")

        # Build DAG from entities and relationships
        dag_data = dag_builder.build_dag(entities, relationships)

        # Generate DAG visualization image
        dag_image_url = None
        try:
            # Create output directory if it doesn't exist
            os.makedirs(DAG_IMAGES_DIR, exist_ok=True)

            # Generate unique filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            unique_id = str(uuid.uuid4())[:8]
            filename = f"dag_{timestamp}_{unique_id}"
            output_path = os.path.join(DAG_IMAGES_DIR, filename)
            
            # Generate the DAG visualization
            logger.info("🎨 Generating DAG visualization...")
            dag_image_path = dag_builder.visualize_and_save_dag(
                entities, 
                relationships, 
                output_path,
                engine='dot'
            )
            
            # Construct the URL for the image
            if dag_image_path and os.path.exists(dag_image_path):
                # Get just the filename from the full path
                image_filename = os.path.basename(dag_image_path)
                dag_image_url = f"/api/dag-image/{image_filename}"
                logger.info(f"✅ DAG image generated: {image_filename}")
            else:
                logger.warning("⚠️ DAG image generation returned no file")
                
        except Exception as img_error:
            logger.error(f"❌ Failed to generate DAG image: {str(img_error)}")
            # Continue without the image

        # Get parser statistics
        parser_stats = parser.get_stats()

        response_data = {
            'success': True,
            'entities': entities,
            'relationships': relationships,
            'dag_data': dag_data,
            'dag_image_url': dag_image_url,
            'stats': parser_stats,
            'metadata': {
                'recipe_length': len(recipe_text),
                'parsing_method': 'llm' if parser.use_llm else 'rules',
                'config': {
                    'llm_provider': Config.LLM_PROVIDER,
                    'model': Config.OPENAI_MODEL,
                    'validation_enabled': Config.ENABLE_VALIDATION
                }
            }
        }

        logger.info("🎉 Recipe parsing completed successfully")
        return jsonify(response_data)

    except Exception as e:
        logger.error(f"❌ Recipe parsing failed: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/classify-recipe', methods=['POST'])
def classify_recipe():
    """Classify recipe endpoint"""
    try:
        if not parser:
            return jsonify({'error': 'Recipe parser not initialized'}), 500

        if not Config.ENABLE_RECIPE_CLASSIFICATION:
            return jsonify({'error': 'Recipe classification feature is disabled'}), 400

        data = request.json
        recipe_text = data.get('recipe_text', '')

        if not recipe_text:
            return jsonify({'error': 'Recipe text is required'}), 400

        logger.info("🏷️ Starting recipe classification")
        classification_result = parser.classify_recipe(recipe_text)

        if 'error' in classification_result:
            logger.error(f"❌ Recipe classification failed: {classification_result['error']}")
            return jsonify(classification_result), 500

        logger.info("✅ Recipe classification completed")
        return jsonify({
            'success': True,
            'classification': classification_result
        })

    except Exception as e:
        logger.error(f"❌ Recipe classification failed: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/analyze-nutrition', methods=['POST'])
def analyze_nutrition():
    """Nutrition analysis endpoint"""
    try:
        if not parser:
            return jsonify({'error': 'Recipe parser not initialized'}), 500

        if not Config.ENABLE_NUTRITION_ANALYSIS:
            return jsonify({'error': 'Nutrition analysis feature is disabled'}), 400

        data = request.json
        recipe_text = data.get('recipe_text', '')

        if not recipe_text:
            return jsonify({'error': 'Recipe text is required'}), 400

        logger.info("🥗 Starting nutrition analysis")
        nutrition_result = parser.analyze_nutrition(recipe_text)

        if 'error' in nutrition_result:
            logger.error(f"❌ Nutrition analysis failed: {nutrition_result['error']}")
            return jsonify(nutrition_result), 500

        logger.info("✅ Nutrition analysis completed")
        return jsonify({
            'success': True,
            'nutrition': nutrition_result
        })

    except Exception as e:
        logger.error(f"❌ Nutrition analysis failed: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get system statistics"""
    try:
        if not parser:
            return jsonify({'error': 'Recipe parser not initialized'}), 500

        # Get parser statistics
        parser_stats = parser.get_stats()

        # Get configuration info
        stats = {
            'parser': parser_stats,
            'config': {
                'llm_provider': Config.LLM_PROVIDER,
                'model': Config.OPENAI_MODEL,
                'features': Config.get_feature_flags(),
                'performance': Config.get_performance_config()
            }
        }

        return jsonify({
            'success': True,
            'stats': stats
        })

    except Exception as e:
        logger.error(f"❌ Failed to get stats: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/dag-image/<filename>')
def serve_dag_image(filename):
    """Serve DAG image files"""
    try:
        return send_from_directory(str(DAG_IMAGES_DIR), filename)
    except Exception as e:
        logger.error(f"❌ Failed to serve DAG image {filename}: {str(e)}")
        return jsonify({'error': 'Image not found'}), 404

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy'})

if __name__ == '__main__':
    logger.info("🚀 Starting Flask application")
    logger.info(f"🌐 Server will be available at http://{Config.HOST}:{Config.PORT}")

    try:
        app.run(
            debug=Config.DEBUG,
            host=Config.HOST,
            port=Config.PORT,
            threaded=True
        )
    except Exception as e:
        logger.error(f"❌ Failed to start Flask application: {e}")
        raise