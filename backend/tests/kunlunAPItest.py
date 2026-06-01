from langchain.chains import LLMChain
from langchain.llms.base import LLM
from langchain.prompts import PromptTemplate
import requests
import json
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class CustomLLM(LLM):
    model_name: str = "KunlunAI"

    @property
    def _llm_type(self) -> str:
        return "custom"

    def _call(self, prompt, **kwargs):
        appcode='eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJhMDJmZmI2MTU2OTQ0NTFjOWI3ZDdlMDM2MjM3NzhhZCIsImlzcyI6ImFwaS1hdXRoLWtleSIsImV4cCI6NDkxMTM1NDkxNX0.KqdmOEkWjpuCiPIyfLjUl63iWgSrnNpWs8Mc4WGayCjNKIrrIfgFl_zLiXivGpsTCWYLoaXfBNu1sYAoRzeeku7_Oc6gFT16E76kKmtqJmATuhjG8mJcgGskOTeui1pYTNsZQ5dLGiaZfCedQ-xtE0iVJrnF9ZFpNWDoRUKnvxEyTKh7d6J3RE1dyJsNw_XF308_ExmrHfwRLC6DoJFEej3Z_1lMBeA9ZDiDqs29eFGSMlRdxqxBexeJFxiQRFnugQBg0oqkaH9dOAtREBA4QCO9K-TYAtjcPWhHSPVIZsy4i0Bpz_xcPI6Y3Ax5xTjwnpUut-As5m-P5_9207VA1Q'
        payload = {
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "stream": False,
            "model": "DeepSeekR1DistillQwen32B"
        }

        data = json.dumps(payload)
        
        # 自定义 POST 请求参数
        response = requests.post(
            url="https://platform.ai.cnpc/kunlun/ingress/api/h3t-hhrrkk/4357c26f9edc46649d4551a340797aff/ai-49aef801a692416983bd31b8fc1deced/service-131ed45355ac4dc29f935d8f1e9f405e/v1/chat/completions",
            headers={
                "Content-Type": "application/json",
                "Authorization": 'Bearer ' + appcode
            },
            data=data,
            verify=False
        )
        print(f"Status Code: {response.status_code}")
        # 解析响应
        return response.text
    @property
    def _identifying_params(self):
        return {"model_name": self.model_name}
    
# 初始化自定义 LLM
llm = CustomLLM()

# 定义提示模板
prompt = PromptTemplate(
    template="{topic} 的相关信息是什么？",
    input_variables=["topic"]
)

# 创建链并执行
chain = LLMChain(llm=llm, prompt=prompt)
result = chain.run("量子计算")
print(result)