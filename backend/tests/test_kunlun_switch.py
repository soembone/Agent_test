import sys
import os
sys.path.append(os.getcwd())
from app.ai_components.customLLM import get_llm_instance, KunLunLLM, SiliconFlowLLM
from app.core.config import settings

def test_switch():
    print("Testing get_llm_instance switch logic...")
    
    # Test SiliconFlow (default or specific)
    sf_model = "Pro/deepseek-ai/DeepSeek-V3"
    llm_sf = get_llm_instance(model_name=sf_model)
    print(f"Model: {sf_model}, Class: {type(llm_sf).__name__}")
    assert isinstance(llm_sf, SiliconFlowLLM)

    # Test KunLun
    kl_model = "DeepSeekR1DistillQwen32B"
    llm_kl = get_llm_instance(model_name=kl_model)
    print(f"Model: {kl_model}, Class: {type(llm_kl).__name__}")
    assert isinstance(llm_kl, KunLunLLM)
    
    # Test KunLun via keyword
    kl_model_2 = "KunLun-Test"
    llm_kl_2 = get_llm_instance(model_name=kl_model_2)
    print(f"Model: {kl_model_2}, Class: {type(llm_kl_2).__name__}")
    assert isinstance(llm_kl_2, KunLunLLM)

    # Test KunLun via keyword (case-insensitive)
    kl_model_3 = "kunlun"
    llm_kl_3 = get_llm_instance(model_name=kl_model_3)
    print(f"Model: {kl_model_3}, Class: {type(llm_kl_3).__name__}, ActualModel: {llm_kl_3.model_name}")
    assert isinstance(llm_kl_3, KunLunLLM)
    assert llm_kl_3.model_name == "DeepSeekR1DistillQwen32B"

    print("Switch logic verification passed.")

if __name__ == "__main__":
    test_switch()
