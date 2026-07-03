# Swaps, AMM, CLMM, DLMM

- Section: Basics Level
- Level Tag: Basics
- Duration: 04 min
- Source: https://www.lparmy.com/academy/basics-4-swaps-amm-clmm

Introduction to Automated Market Makers and different liquidity models.

## Video
- [Swaps, AMM, CLMM, DLMM](https://www.youtube.com/embed/m2EaN3D7OfM?rel=0&modestbranding=1)






## Video Transcript

_Source: YouTube transcript captions (full transcript merged for readability)._

<!-- VIDEO_TRANSCRIPT_START -->
Now, we're going to talk about an AMM, the automated market maker, which I talked about earlier. That's what DEX's use to do this. It's smart contracts. It's the liquidity pools. There's multiple different kinds, but the very basic one out there is called just an AMM. Okay? And this is like a drawing of what that looks like. Um, you've got the liquidity pool, two tokens. Um, liquidity providers provide those tokens. The users they swap and they pay a fee for that and the liquidity provider gets that fee. It's using something called the constant product or x [clears throat] * y equals k. It's maintaining a constant balance of these.

That doesn't mean that there's 5050 of the two tokens in the pool. It just means that whenever X is traded for Y, the quantity of both in the pool changes and the price adjusts to be able to maintain the constant in that. And this is not concentrated liquidity. So you also have something called a CLMM or Meteor's case the DMM concentrated liquidity uses far more complicated formulas to maintain the balance and it's all within the individual bins or price points. Um it uses these specific price ranges to focus liquidity. Um, and that just means it's more capital efficient and the liquidity provider can earn more money off of these fees.

Um, and so they are swaps happen within these individual bins or ticks, uh, if you will, price ticks. And when all the one token is swapped to the other, that's whenever the pool price can change to the next point. Um now, so here's one of the things that's important to look. We're going to look at this and this is just a very basic liquidity pool. Uh the blue is or teal is soul and the purple is the MIT token. It's defined within a very specific price range here, a minimum price and a maximum price. And so here is this bin is a specific price point.

When swaps happen and all of one token is exchanged for the other, then the price can move to the next bin. Um, and it can go either direction. But here's something that can happen to you. If all of one token is exchanged for the other and that means the price moves below your range then you are left with only that one token. So in this particular example I was in a USDC and a met pool. The price of MET went down to 0.4823. Now all of my USDC is converted into MET. Okay. So I not trading in the traditional sense, but if I was to withdraw my liquidity at this point, all I would have is MET and it doesn't matter how much USDC that I put in or anything like that, it's exchanged.

Conversely, if the price goes all the way up, I no longer have any more met. I have all USDC.
<!-- VIDEO_TRANSCRIPT_END -->

## Images
- Alt: automated market maker - AMM
  - Source: https://www.lparmy.com/academy/11-basics.png
- Alt: what is CLMM and DLMM
  - Source: https://www.lparmy.com/academy/12-basics.png

## Lesson Content

### What You'll Learn

From basic AMMs to Concentrated Liquidity (CLMM) and Dynamic Liquidity (DLMM).

-   Understand AMM basics
-   Learn about CLMM
-   Introduction to DLMM

### Key Insights

- AMMs allow permissionless trading
- CLMM improves capital efficiency
- DLMM offers dynamic fees and bins

## Self-Check Quiz
Progress shown on page: 1 / 3
Question: What does AMM stand for?
Options:
- Automated Money Maker
- Automated Market Maker
- Automatic Mining Machine
- Advanced Market Mechanism

## Next Module
- https://www.lparmy.com/academy/basics-5-key-terms
