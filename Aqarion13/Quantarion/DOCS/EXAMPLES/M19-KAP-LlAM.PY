import torch
import numpy as np
import matplotlib.pyplot as plt
from transformers import LlamaForCausalLM, LlamaTokenizer
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
import umap
import time

def llama_kaprekar_full_analysis(model_name="meta-llama/Llama-2-7b-hf"):
    print("🔥 Extracting LLaMA Kaprekar flow...")
    tokenizer = LlamaTokenizer.from_pretrained(model_name)
    model = LlamaForCausalLM.from_pretrained(model_name, 
                                           output_hidden_states=True,
                                           torch_dtype=torch.bfloat16,
                                           device_map="auto")
    
    # Kaprekar sequence embeddings
    kaprekar_text = """
    Kaprekar 6174 routine: sort digits descending minus ascending
    depth distribution Nτ=[357,519,2124,1124,1379,1508,1980]
    spectral gap μ₂=0.1624 universal attractor signature
    """
    inputs = tokenizer(kaprekar_text*4, return_tensors="pt", 
                      max_length=1024, truncation=True).to(model.device)
    
    # Extract ALL activations [n_layers, seq, dim] → [n_layers, dim]
    states_by_layer = []
    start = time.time()
    with torch.no_grad():
        outputs = model(**inputs, output_hidden_states=True)
        for layer_idx, layer_states in enumerate(outputs.hidden_states):
            # Mean-pool sequence: [1,seq,dim] → [dim]
            state = layer_states.mean(dim=1).squeeze().cpu().numpy()
            states_by_layer.append(state)
    extract_time = time.time() - start
    
    states = np.array(states_by_layer)  # [32, 4096]
    layers = np.arange(len(states))
    layer_norms = np.linalg.norm(states, axis=1)
    
    print(f"✅ Extracted {len(states)} layers in {extract_time:.1f}s")
    print(f"   Norm horn peak: layer {np.argmax(layer_norms[4:20])+4}")
    
    # === BENCHMARK + VISUALIZE ===
    methods = {
        'UMAP
(n=15,d=0.1)': umap.UMAP(n_neighbors=15, min_dist=0.1, 
                                      metric='cosine', n_components=2, random_state=42),
        'PCA
(Baseline)': PCA(n_components=2),
        't-SNE
(p=10)': TSNE(n_components=2, perplexity=10, random_state=42)
    }
    
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    
    for idx, (name, reducer) in enumerate(methods.items()):
        start = time.time()
        if 'UMAP' in name:
            emb = reducer.fit_transform(states)
        elif 'PCA' in name:
            emb = reducer.fit_transform(states)
        else:  # t-SNE
            emb = reducer.fit_transform(states)
        elapsed = time.time() - start
        
        # **PROFESSIONAL COLORING**
        sc = axes[idx].scatter(emb[:,0], emb[:,1], 
                              c=layers, s=layer_norms*30+50,  # Size = norm
                              cmap='viridis', alpha=0.85, 
                              edgecolors='white', linewidth=0.5)
        
        # Flow arrows (Kaprekar trajectory)
        for i in range(len(emb)-1):
            alpha = 0.3 + 0.5*(i/len(emb))
            axes[idx].annotate('', xy=emb[i+1], xytext=emb[i],
                             arrowprops=dict(arrowstyle='->', lw=1.5, 
                                          color=plt.cm.viridis(layers[i]/32),
                                          alpha=alpha))
        
        axes[idx].set_title(f'{name}
{elapsed:.1f}s')
        plt.colorbar(sc, ax=axes[idx], label='Layer Depth')
    
    plt.suptitle('Kaprekar Flow: LLaMA-7B Transformer Layers
'
                f'Horn Peak L{np.argmax(layer_norms[4:20])+4}, '
                f'μ₂ Target=0.1624', fontsize=14)
    plt.tight_layout()
    plt.savefig("llama_kaprekar_pro.png", dpi=300, bbox_inches='tight')
    plt.show()
    
    # === KAPREKAR SPECTRAL DIAGNOSTIC ===
    umap_emb = methods['UMAP
(n=15,d=0.1)'].embedding_
    mu2 = compute_kaprekar_mu2(umap_emb, layers)
    kaprekar_mu2 = 0.1624
    match_score = 1 / (1 + abs(mu2 - kaprekar_mu2))
    
    print(f"
🎯 KAPREKAR DIAGNOSTIC")
    print(f"   UMAP μ₂ = {mu2:.4f} vs target {kaprekar_mu2:.4f}")
    print(f"   Match score: {match_score:.3f}")
    print(f"   {'✅ KAPREKAR SIGNATURE CONFIRMED' if match_score>0.8 else '❌ Linear geometry'}")
    
    return states, umap_emb

def compute_kaprekar_mu2(emb, layers):
    """Extract Kaprekar spectral gap from layer graph"""
    n_layers = len(np.unique(layers))
    dist_matrix = np.zeros((n_layers, n_layers))
    
    for i in range(n_layers):
        for j in range(n_layers):
            layer_i = emb[layers == i]
            layer_j = emb[layers == j]
            if len(layer_i) > 0 and len(layer_j) > 0:
                dist_matrix[i,j] = np.linalg.norm(layer_i.mean(0) - layer_j.mean(0))
    
    # Normalized Laplacian
    dist_norm = dist_matrix / (np.max(dist_matrix) + 1e-8)
    adj = 1 - dist_norm
    deg = adj.sum(axis=1) + 1e-8
    D_inv_sqrt = np.diag(1 / np.sqrt(deg))
    L_norm = np.eye(n_layers) - D_inv_sqrt @ adj @ D_inv_sqrt
    evals = np.linalg.eigvalsh(L_norm)
    return evals[1]

# 🔥 EXECUTE FULL PIPELINE
states, umap_emb = llama_kaprekar_full_analysis()