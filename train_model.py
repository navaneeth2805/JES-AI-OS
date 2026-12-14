"""Explicit offline CLI: train adapter weights from a local HF-format model directory.
Never called by the web server. No downloads or remote model code.
"""
import hashlib
import argparse
import json
from pathlib import Path
from modelstudio import TrainingConfig


def load_bundle(path):
    if path.stat().st_size>10*1024*1024: raise ValueError('Bundle too large.')
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    if data['format']!='jes-training-v1': raise ValueError('Unknown bundle format.')
    config=TrainingConfig.model_validate(data['config'])
    if config.method=='qlora' and config.device!='cuda': raise ValueError('QLoRA requires CUDA.')
    if not 1<=len(data['train'])<=500 or len(data['eval'])>500: raise ValueError('Invalid dataset size.')
    seen=set()
    from modelstudio import normalize, Example
    for split in ('train','eval'):
        for row in data[split]:
            m=row['messages']
            if len(m)!=2 or [x['role'] for x in m]!=['user','assistant']: raise ValueError('Expected user/assistant pair.')
            example=Example(prompt=m[0]['content'],answer=m[1]['content'],split=split,language=row['language'])
            key=normalize(example.prompt)
            if key in seen: raise ValueError('Duplicate prompts across dataset.')
            seen.add(key)
    return data,config


def encode(tokenizer,row,max_length):
    messages=row['messages']
    prefix=tokenizer.apply_chat_template(messages[:1],tokenize=True,add_generation_prompt=True)
    full=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=False)
    if not isinstance(full,list) or not isinstance(prefix,list) or full[:len(prefix)]!=prefix or len(full)<=len(prefix):
        raise ValueError('Chat template is not compatible with assistant-only masking.')
    if len(full)>max_length: raise ValueError('Example exceeds token limit; increase max length or shorten example.')
    return full,[-100]*len(prefix)+full[len(prefix):]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=Path,required=True);p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--confirm',action='store_true');p.add_argument('--validate-only',action='store_true');args=p.parse_args()
    data,cfg=load_bundle(args.bundle)
    if args.validate_only:
        print(f"Valid bundle: {len(data['train'])} training / {len(data['eval'])} evaluation examples");return
    if not args.confirm: p.error('Use --confirm to start local training.')
    if not args.base.is_dir() or not (args.base/'config.json').is_file(): p.error('Base must be a downloaded Hugging Face model directory, not an Ollama tag.')
    if args.output.exists(): p.error('Choose a new output folder; nothing is overwritten.')
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
    from peft import LoraConfig,get_peft_model,prepare_model_for_kbit_training
    if cfg.device=='cuda' and not torch.cuda.is_available(): p.error('CUDA unavailable; install the correct PyTorch build or use CPU LoRA.')
    torch.manual_seed(42)
    tokenizer=AutoTokenizer.from_pretrained(str(args.base.resolve()),local_files_only=True,trust_remote_code=False)
    train=[encode(tokenizer,r,cfg.max_length) for r in data['train']];evaluation=[encode(tokenizer,r,cfg.max_length) for r in data['eval']]
    kwargs=dict(local_files_only=True,trust_remote_code=False,use_safetensors=True)
    if cfg.method=='qlora': kwargs.update(quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={'':0})
    else: kwargs['torch_dtype']=torch.float32 if cfg.device=='cpu' else torch.float16
    model=AutoModelForCausalLM.from_pretrained(str(args.base.resolve()),**kwargs)
    if cfg.method=='qlora': model=prepare_model_for_kbit_training(model)
    else: model=model.to(cfg.device)
    model.config.use_cache=False
    model=get_peft_model(model,LoraConfig(r=cfg.rank,lora_alpha=cfg.rank*2,lora_dropout=0.05,target_modules='all-linear',task_type='CAUSAL_LM'))
    # Keep trainable weights in FP32, even when frozen base uses FP16.
    for param in model.parameters():
        if param.requires_grad: param.data=param.data.float()
    optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=cfg.learning_rate)
    def loss_for(pair):
        ids,labels=pair
        return model(input_ids=torch.tensor([ids],device=cfg.device),labels=torch.tensor([labels],device=cfg.device)).loss
    def evaluate_loss():
        model.eval(); values=[]
        with torch.no_grad():
            for pair in evaluation:
                value=float(loss_for(pair).cpu())
                if not __import__('math').isfinite(value): raise RuntimeError('Non-finite evaluation loss.')
                values.append(value)
        return sum(values)/len(values) if values else None
    baseline=evaluate_loss()
    metrics=[]
    for epoch in range(cfg.epochs):
        model.train()
        for i in torch.randperm(len(train)).tolist():
            optimizer.zero_grad();loss=loss_for(train[i]);
            if not torch.isfinite(loss): raise RuntimeError('Non-finite training loss; lower learning rate or change precision.')
            loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);optimizer.step()
            record={'epoch':epoch+1,'example':i+1,'loss':float(loss.detach().cpu())};metrics.append(record);print(json.dumps(record),flush=True)
    final_loss=evaluate_loss()
    args.output.mkdir(parents=True,exist_ok=False);model.save_pretrained(args.output,safe_serialization=True);tokenizer.save_pretrained(args.output)
    (args.output/'training-report.json').write_text(json.dumps({'config':cfg.model_dump(),'steps':metrics,'eval_loss':final_loss,'baseline_eval_loss':baseline,'bundle_sha256':hashlib.sha256(args.bundle.read_bytes()).hexdigest()},indent=2),encoding='utf-8')
    print('Adapter saved. Merge/convert with a compatible tool before Ollama use; this CLI does not create an Ollama model.')

if __name__=='__main__': main()
