# Swaps, Aggregators, Validators

- Section: Basics Level
- Level Tag: Basics
- Duration: 06 min
- Source: https://www.lparmy.com/academy/basics-3-swaps-aggregators

How swaps work, what aggregators do, and the role of validators.

## Video
- [Swaps, Aggregators, Validators](https://www.youtube.com/embed/QMjdQO1wr3o?rel=0&modestbranding=1)






## Video Transcript

_Source: YouTube transcript captions (full transcript merged for readability)._

<!-- VIDEO_TRANSCRIPT_START -->
Okay. So now we talk about a DEX aggregator. Okay. Because on a centralized exchange, everything happens in one place. Okay. They're on the the you're doing the swap, they've got the liquidity, all of that. It all happens right there. But in DeFi, we need something else to actually facilitate that swap. Um Jupiter is one of the most popular uh well-known examples on Salana. It's a DEX aggregator. It's not actually a DEX itself. Okay. So, what it's doing is it's going out and it's searching multiple DEXs to find liquidity and the best price for the swapper. Um Jupiter doesn't take a fee for that. Um, and so you'll see they're they're what when you're going and doing a swap, what's happening under the hood is they go out and they look across all the dexes and they're trying to find the best price for the swapper.

and it may check multiple routes, but the key factors in where a swap comes from or ends up being exchanged on depends a lot on what are the fees on that liquidity pool. Is there enough liquidity there to facilitate the swap and also something called slippage which we'll talk about here uh in a bit. I actually want to show you guys a example of exactly what that looks like. So, I'm going to pick some tokens here and let's go with this one right here, useless. So, let's just say that I want to sell my useless for soul. And right here, I could see if I click so we can see what's going on the route.

Okay, I want to see the route. I'm going to click one market. Okay. And we'll see right now this will route through the OKX DEX router. And this can actually change. This can change multiple times. Um, but it's giving those quotes. And you can see we now it's actually changing. It's finding different routes at any given moment. It's wanting to route through these different pools. It may even split it up into multiple transactions to uh again get you the best price. But this is kind of what's happening underneath the hood. Whenever you're going to do a swap, it's going to find the best price for you.

No matter where that is, it could be across multiple exchanges to do that. All right. So now I'm going to talk about the validators. All right. And I won't go too deep because this is a very complicated thing. But what you need to understand is the validators is like the backbone of the network. Um they process the transactions on the blockchain using a consensus method. So they like agree they validate transactions and they actually create the blocks on the blockchain itself and it provides that history uh of all transactions that ever happened on the blockchain ever. um they have to deposit uh quite a bit of soul uh as collateral uh and that helps ensure that they're operating fairly and honestly um because if they are giving bad transactions, writing bad blocks or doing nefarious things, they can be slashed, have their money taken.

Um so that's the incentive for them to operate correctly. Um they may even create a uh a liquid staking token or aka LST. Um and one of the things that does is allows individuals such as yourselves uh in a way to participate in these rewards because the validators they get paid to do this. Whenever they are validating transactions they are paid in a small amount of soul. Um and so that's the reward. That's the reward for running the validator. It's very hard to set up and expensive. So, it does that. Um, I've listed some examples at the top. You may have seen some of these tokens before, such as LP Soul, that's also known as uh LP Army Soul, uh, Jeep Soul, Geto Soul, MS Soul, and then there's a ton more.

Um, but here's another visual of exactly how that works. Anyway, what's happening when you're doing a transaction? You got the transaction, it's submitted. An RPC or remote procedure call node is listening for that. The validators are picking up that on the RPC nodes and they use like a voting system. uh the more soul that they have put up as collateral, the more likely they are to actually get these transactions. Um they make sure that the transaction is good and all of that stuff and then they write it to the blockchain. Um so that's how it works. They are critical to um the entire network.
<!-- VIDEO_TRANSCRIPT_END -->

## Images
- Alt: DEX aggregator
  - Source: https://www.lparmy.com/academy/8-basics.png
- Alt: Solana valideato
  - Source: https://www.lparmy.com/academy/9-basics.png
- Alt: The path of a Solana transaction
  - Source: https://www.lparmy.com/academy/10-basics.png

## Lesson Content

### What You'll Learn

Explaining the mechanics of swapping tokens, how aggregators find the best price, and who validators are.

-   Understand token swaps
-   Learn about DEX aggregators (like Jupiter)
-   Understand the role of validators

### Key Insights

- Aggregators split trades across multiple DEXs for better pricing
- Validators process transactions on the blockchain

## Self-Check Quiz
Progress shown on page: 1 / 3
Question: What is the main function of a DEX Aggregator?
Options:
- To create new tokens
- To find the best price across multiple DEXs
- To validate transactions
- To store your crypto

## Next Module
- https://www.lparmy.com/academy/basics-4-swaps-amm-clmm
