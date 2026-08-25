import streamlit as st
import base64
from ncp_api import get_vpc_list, get_subnet_list, get_server_list, get_targetgroup_list, get_target_list, get_loadbalancer_list
from diagram import build_diagram
from diagram_pptx import build_pptx

st.title("NCP 인프라 구성도 자동 생성기")

access_key = st.text_input("Access Key")
secret_key = st.text_input("Secret Key", type="password")

if st.button("조회"):
    if not access_key or not secret_key:
        st.error("access key와 secret key를 모두 입력해주세요.")
    else:
        try:
            with st.spinner("NCP에서 리소스 정보를 가져오는 중..."):
                vpcs = get_vpc_list(access_key, secret_key)
                subnets = get_subnet_list(access_key, secret_key)
                servers = get_server_list(access_key, secret_key)

            if "error" in vpcs:
                st.error("조회에 실패했어요. Access Key와 Secret Key를 다시 확인해주세요.")
            else:
                st.session_state["vpc_list"] = vpcs["getVpcListResponse"]["vpcList"]
                st.session_state["subnet_list"] = subnets["getSubnetListResponse"]["subnetList"]
                st.session_state["server_list"] = servers["getServerInstanceListResponse"]["serverInstanceList"]
                st.session_state["access_key"] = access_key
                st.session_state["secret_key"] = secret_key
                st.session_state["loaded"] = True
        except Exception as e:
            st.error("조회 중 문제가 발생했어요. 키를 확인하거나 잠시 후 다시 시도해주세요.")

if st.session_state.get("loaded"):
    vpc_list = st.session_state["vpc_list"]
    subnet_list = st.session_state["subnet_list"]
    server_list = st.session_state["server_list"]
    access_key = st.session_state["access_key"]
    secret_key = st.session_state["secret_key"]

    names = [f"{v['vpcName']} ({v['ipv4CidrBlock']})" for v in vpc_list]
    idx = st.selectbox("VPC 선택", range(len(names)), format_func=lambda i: names[i])
    selected_vpc = vpc_list[idx]

    vpc_subnets = [s for s in subnet_list if s["vpcNo"] == selected_vpc["vpcNo"]]
    vpc_servers = [sv for sv in server_list if sv["vpcNo"] == selected_vpc["vpcNo"]]

    lb_groups = []
    with st.spinner("로드밸런서 정보를 확인하는 중..."):
        try:
            lb_resp = get_loadbalancer_list(access_key, secret_key)
            lb_id_to_name = {
                lb["loadBalancerInstanceNo"]: lb["loadBalancerName"]
                for lb in lb_resp.get("getLoadBalancerInstanceListResponse", {}).get("loadBalancerInstanceList", [])
            }

            tg_resp = get_targetgroup_list(access_key, secret_key, selected_vpc["vpcNo"])
            target_groups = tg_resp.get("getTargetGroupListResponse", {}).get("targetGroupList", [])
            for tg in target_groups:
                lb_no = tg.get("loadBalancerInstanceNo")
                if not lb_no:
                    continue
                targets_resp = get_target_list(access_key, secret_key, tg["targetGroupNo"])
                targets = targets_resp.get("getTargetListResponse", {}).get("targetList", [])
                server_names = [t["targetName"] for t in targets]
                if not server_names:
                    continue
                lb_groups.append({
                    "lb_name": lb_id_to_name.get(lb_no, tg.get("targetGroupName", "LB")),
                    "servers": server_names,
                })
        except Exception as e:
            st.warning(f"LB-서버 연결 정보를 못 가져왔어요 (LB 없이 표시돼요): {e}")

    with st.spinner("구성도를 그리는 중..."):
        image_path = build_diagram(selected_vpc, vpc_subnets, vpc_servers, lb_groups)

        with open(image_path, "rb") as f:
            img_bytes = f.read()
        img_b64 = base64.b64encode(img_bytes).decode()
        st.markdown(
            f'<img src="data:image/png;base64,{img_b64}" style="width:100%">',
            unsafe_allow_html=True
        )

        pptx_path = build_pptx(selected_vpc, vpc_subnets, vpc_servers, lb_groups)

    with open(pptx_path, "rb") as f:
        st.download_button("PPTX로 다운로드", f, file_name=f"{selected_vpc['vpcName']}_diagram.pptx")
