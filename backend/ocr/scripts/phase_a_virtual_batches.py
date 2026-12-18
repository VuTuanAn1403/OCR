"""Pack original recognition groups while preserving their EOS lifetime.

No new weights, padding, token limit, confidence rule or retry policy. This is
an isolated E01 experiment. Floating-point changes from physical batching are
still reported, never described as exact probability parity.
"""
from collections import defaultdict


def logical_lifetime_decode(image, model, groups, *, max_seq_length=128):
    import numpy as np
    import torch
    from vietocr.tool.translate import softmax
    model.eval()
    with torch.no_grad():
        memory=model.transformer.forward_encoder(model.cnn(image))
        sentences,probabilities=[[1]*len(image)],[[1]*len(image)]
        finished=[False]*len(image)
        stop=[None]*len(groups)
        step=0
        while step<=max_seq_length and not all(finished):
            target=torch.LongTensor(sentences).to(image.device)
            output,memory=model.transformer.forward_decoder(target,memory)
            output=softmax(output,dim=-1).to('cpu')
            values,indices=torch.topk(output,5)
            tokens=indices[:,-1,0].tolist()
            probabilities.append(values[:,-1,0].tolist())
            sentences.append(tokens)
            step+=1
            for i,token in enumerate(tokens):finished[i]=finished[i] or token==2
            for i,group in enumerate(groups):
                if stop[i] is None and all(finished[j] for j in group):stop[i]=step
        sentences=np.asarray(sentences).T
        probabilities=np.asarray(probabilities).T
        readings=[None]*len(image)
        for group,end in zip(groups,stop):
            # A logical group without EOS runs the unchanged 129-step horizon.
            end=step if end is None else end
            for i in group:
                tokens=sentences[i,:end+1]
                scores=np.multiply(probabilities[i,:end+1],tokens>3)
                confidence=float(np.sum(scores)/(scores>0).sum())
                readings[i]=(tokens.tolist(),confidence)
        return readings


def recognize_virtual_batches(engine, images, physical_batch_size=32):
    import torch
    from vietocr.tool.translate import process_input, resize
    if engine.line_upscale!=1 or physical_batch_size<4:
        raise ValueError('Virtual batching requires baseline line_upscale=1 and physical cap>=4')
    predictor=engine._recognizer
    dataset=predictor.config['dataset']
    order=sorted(range(len(images)),key=lambda i:images[i].width/images[i].height)
    by_width=defaultdict(list)
    # Original _recognize_crops batch_size=4 and Predictor width bucketing.
    for start in range(0,len(order),4):
        local=defaultdict(list)
        for i in order[start:start+4]:
            width,_=resize(*images[i].size,dataset['image_height'],dataset['image_min_width'],dataset['image_max_width'])
            local[width].append(i)
        for width,group in local.items():by_width[width].append(group)
    texts,probabilities=['']*len(images),[0.]*len(images)
    for groups in by_width.values():
        pending=[]
        size=0
        packs=[]
        for group in groups:
            if pending and size+len(group)>physical_batch_size:
                packs.append(pending);pending=[];size=0
            pending.append(group);size+=len(group)
        if pending:packs.append(pending)
        for packed in packs:
            indices=[i for group in packed for i in group]
            local=[];offset=0
            for group in packed:
                local.append(list(range(offset,offset+len(group))));offset+=len(group)
            tensors=[process_input(images[i],dataset['image_height'],dataset['image_min_width'],dataset['image_max_width']) for i in indices]
            batch=torch.cat(tensors,0).to(predictor.device)
            readings=logical_lifetime_decode(batch,predictor.model,local)
            for index,(tokens,confidence) in zip(indices,readings):
                texts[index],probabilities[index]=predictor.vocab.decode(tokens),confidence
    return texts,probabilities
