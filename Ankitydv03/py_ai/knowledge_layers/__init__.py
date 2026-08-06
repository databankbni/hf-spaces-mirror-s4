# =====================================================
# KNOWLEDGE LAYERS PACKAGE
# =====================================================
# Hyperlocal knowledge layers for Varanasi
# =====================================================

from .food_hyperlocal import FoodHyperlocalKnowledge
from .chai_hyperlocal import ChaiHyperlocalKnowledge
from .general_knowledge import GeneralKnowledge
from .areas_knowledge import AreasKnowledge
from .knowledge_layer_manager import KnowledgeLayerManager

# Keep template layers for future use
from .temples_hyperlocal import TemplesHyperlocalKnowledge
from .shopping_hyperlocal import ShoppingHyperlocalKnowledge

__all__ = [
    'FoodHyperlocalKnowledge',
    'ChaiHyperlocalKnowledge',
    'GeneralKnowledge',
    'AreasKnowledge',
    'TemplesHyperlocalKnowledge',
    'ShoppingHyperlocalKnowledge',
    'KnowledgeLayerManager'
]
