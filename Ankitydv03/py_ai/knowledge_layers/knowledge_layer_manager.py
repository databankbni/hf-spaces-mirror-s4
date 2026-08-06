# =====================================================
# KNOWLEDGE LAYER MANAGER
# =====================================================
# Orchestrates multiple knowledge layers with priority-based retrieval
# =====================================================

from typing import Optional, Tuple, List, Dict
import logging

logger = logging.getLogger(__name__)


class KnowledgeLayerManager:
    """
    Manages multiple knowledge layers and queries them in priority order.

    Priority System:
    1. Hyperlocal Knowledge (Food, Transport, etc.) - Highest priority, 0.85-0.95 confidence
    2. General Knowledge Base - Medium priority, 0.70-0.85 confidence
    3. Fallback responses - Lowest priority, 0.50-0.70 confidence
    """

    def __init__(self):
        self.layers = []
        self.layer_stats = {}

        logger.info("Initializing Knowledge Layer Manager")

    def register_layer(self, layer, priority: int = 50):
        """
        Register a knowledge layer.

        Args:
            layer: Knowledge layer instance with query() method
            priority: Higher = checked first (default: 50)
        """
        self.layers.append({
            'instance': layer,
            'priority': priority,
            'name': layer.name if hasattr(layer, 'name') else layer.__class__.__name__
        })

        # Sort by priority (highest first)
        self.layers.sort(key=lambda x: x['priority'], reverse=True)

        # Initialize stats
        self.layer_stats[layer.name if hasattr(layer, 'name') else layer.__class__.__name__] = {
            'queries': 0,
            'hits': 0,
            'avg_confidence': 0.0
        }

        logger.info(f"Registered layer: {layer.name if hasattr(layer, 'name') else layer.__class__.__name__} with priority {priority}")

    def query(self, user_query: str, min_confidence: float = 0.60) -> Optional[Tuple[str, float, str]]:
        """
        Query all knowledge layers in priority order.

        Args:
            user_query: User's question
            min_confidence: Minimum confidence threshold (0.0-1.0)

        Returns:
            (answer, confidence, source_layer) or None if no match
        """
        if not self.layers:
            logger.warning("No knowledge layers registered!")
            return None

        best_result = None
        best_confidence = min_confidence
        best_layer = None

        # Query each layer in priority order
        for layer_info in self.layers:
            layer = layer_info['instance']
            layer_name = layer_info['name']

            try:
                # Update stats
                self.layer_stats[layer_name]['queries'] += 1

                # Query the layer
                result = layer.query(user_query)

                if result:
                    answer, confidence = result

                    # Update stats
                    self.layer_stats[layer_name]['hits'] += 1

                    # Track if this is the best result so far
                    if confidence > best_confidence:
                        best_result = answer
                        best_confidence = confidence
                        best_layer = layer_name

                    # If high confidence (>0.85), return immediately
                    if confidence >= 0.85:
                        logger.info(f"High confidence answer from {layer_name}: {confidence:.2f}")
                        return (answer, confidence, layer_name)

            except Exception as e:
                logger.error(f"Error querying {layer_name}: {str(e)}")
                continue

        # Return best result found (if any)
        if best_result:
            logger.info(f"Best answer from {best_layer}: {best_confidence:.2f}")
            return (best_result, best_confidence, best_layer)

        return None

    def get_stats(self) -> Dict:
        """Get statistics for all knowledge layers"""
        stats = {}
        for layer_name, layer_stat in self.layer_stats.items():
            hit_rate = (layer_stat['hits'] / layer_stat['queries'] * 100) if layer_stat['queries'] > 0 else 0
            stats[layer_name] = {
                'queries': layer_stat['queries'],
                'hits': layer_stat['hits'],
                'hit_rate': f"{hit_rate:.1f}%"
            }
        return stats

    def get_available_layers(self) -> List[str]:
        """Get list of available knowledge layers"""
        return [layer['name'] for layer in self.layers]


# Example usage
if __name__ == "__main__":
    from food_hyperlocal import FoodHyperlocalKnowledge

    # Initialize manager
    manager = KnowledgeLayerManager()

    # Register layers (with priorities)
    food_layer = FoodHyperlocalKnowledge()
    manager.register_layer(food_layer, priority=90)  # High priority

    # Test queries
    test_queries = [
        "What to eat in Lanka?",
        "Food near Assi Ghat",
        "Best restaurants in Godowlia?"
    ]

    for query in test_queries:
        result = manager.query(query)
        if result:
            answer, confidence, source = result
            print(f"\nQ: {query}")
            print(f"Source: {source} (confidence: {confidence:.2f})")
            print(f"A: {answer[:200]}...\n")
        else:
            print(f"\nQ: {query}")
            print("No answer found\n")

    # Print stats
    print("\nKnowledge Layer Statistics:")
    print(manager.get_stats())
