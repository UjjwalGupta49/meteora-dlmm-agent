# Understanding the DLMM Basics

- Section: Beginner Level
- Level Tag: Beginner
- Duration: 31 min
- Source: https://www.lparmy.com/academy/lesson-1-4-dlmm-definition

Deep dive into Dynamic Liquidity Market Maker (DLMM) technology and its benefits.

## Video
- [Understanding the DLMM Basics](https://www.youtube.com/embed/0V6ZLkmfe-g?rel=0&modestbranding=1)






## Video Transcript

_Source: YouTube transcript captions (full transcript merged for readability)._

<!-- VIDEO_TRANSCRIPT_START -->
All right. Now, we're going to get into the DLMM. It's like the CLMM, but better. The dynamic liquidity market maker allows you to shape your liquidity and help you maximize your fee generation. It's got dynamic fees, flexible strategies. You can put in just one token if you wish. You don't have to put in a balanced deposit. You can use however much you'd like. And we'll talk about the zero slippage price bins here in a second. Let's go in here. What exactly is a bin? Well, a bin, simply [snorts] put, is a container that holds liquidity. A bin can hold one token, two tokens, or no token at all.

Once bins are created, they're created at very at fixed price points, and they don't move from that price point. We can see here token Y and token X. The active bin is the only bin that can have both tokens in it. So that's like that one bin is where the trading is happening. Okay. Now here in this more real example, we see UBTC and CBBTC. We've got CBBTC here in purple and WBTC in teal. This is the active bin. It's got some of both tokens in there. Once all of the CBBTC is sold for this in this particular bin, then the price will move to the next bin.

It won't move until all of that is sold for the others. If, for example, this filled up with CBBTC, then the price would move down. That's how it works in the directions. And we can see all of these individual price points along the way. That's what those are. Now, when you're looking at this, you'll see this is a representation of your liquidity in the pool. On top below, you'll see gray bars that it shows your liquidity plus everybody else's liquidity in that same pool. So, you don't own the bins. You're sharing the bins with everybody else who has deposited into that pool. And they're not they're never destroyed.

Once they're created, they live on the blockchain forever. Even if they are used, it doesn't matter. They exist forever. Okay. So now we got to talk about bin step. That is simply put the difference in price from one bin to the next. Okay. It uses basis points and there's different bin steps possible. This specific one is a one bin step pool. It's the smallest possible. One bin step means one basis point. That's 0.00001. 0001. Okay, the math is simple. We take the current price and then we multiply it by one plus the basis point. So 1.001 and then we get the next price, the next bin.

You want to go down, just use division. But that's it simply. Now, this is where a lot of people get hung up and I have a lot of this information in the boot camp resources. So if you need to review this, go on. We're going to keep going with this and give some more explanation on it. Here's a another example of a bin step, a 50 bin step. We can see here in this particular pool, we have soul and IO and it's 0.01231. The price moved up one. So, we can see it is 0.01237. We did the math there. So, the basis points. So the 50 bin step each bin is wider than the one bin step.

It's it that single bin covers a larger price range. The larger the bin step, the more price range that it will cover. So we see here you see the pattern how this works. 100 bin steps, all this stuff. Here's a visual example of the difference between a large bend step and a small bend step. We see we have a price range of 169 to 169.25. This large bin step, it only required two bins to cover that difference in price. A smaller bin step is requiring eight to cover that same amount in price. Why is that important? Why not have the same size for everything? Well, there's different reasons for that and we're really going to kind of get into that.

But the smaller the bin step, the more it can move. Okay? So, it takes more price action, more change in price in the large bin step for it to move from one bin to the other because it's a greater difference in price. Okay, this is more useful say on large uh small ink very volatile memes what have you. Your smaller bend step is used more in say things like stables more wellestablished tokens that sort of thing because those large bin steps there's not enough price movement for that to work very well. So you need a smaller bend step for it to go through. Okay. Okay.

Now, bend steps and base fees on pools have a correlation. They're kind of tied together. You can't have like for example here a 5% base fee. You can't have that on a one binstep pools. Just not possible. There's different configurations. This is not all of them. There's a lot out there. But what you need to understand generally speaking is the smaller the base fee generally speaking the smaller the bend steps are. A larger base fee is usually larger bin steps. There are some small exceptions to that but not really. A lot of it is like that. Okay. So feed generation here kind of just adding on to what we talked about a second ago.

Each time you move from one bin to the next, that's like a fee event. It can actually trigger something called dynamic fees. The more it's moving through bins back and forth, the more that dynamic fee is triggered, it can go higher. And I'll show you guys dynamic fees here in a bit. But that's what that looks like. A lower bend step pool can capture more volume than a higher bend step. But sometimes you need that higher bin step in order to cover a greater range. Any swaps that happen within a single bin. There's no slippage for the trader. Okay? And that makes it more attractive for say Jupiter to route that trade through your pool.

And I hope that makes sense. You want your pool to be attractive in order to get trades to come through it. If there's no slippage, that's a good thing for the trader and then in turn it's a good thing for you. Smaller bin steps, there can be more slippage because it may have to move through more bins for that to happen. All right, now we're going to get into shape steel strategies. This is one of the great things about the deal. Our first strategy, the basic is spot. It's an even uniform distribution. It's what any CLM out there that like you might find that on Orca and Radium that's what they operate the CLMM it's even distribution across all the bins but we'll see here everything here in TL's soul and this or actually USDC soul whatever it's an even distribution okay the curve this is usually used to in your more stable pools and is allowing you to focus that liquidity at a single point.

Let's say you think that the price of USDC and soul is going to stay right around here for a while. If you use that curve, you're focusing more of your liquidity right here. So, this is max fee generation. The downside is is if the price swings to the outsides, you're not earning as many fees because you don't have as much liquidity in those bins. There's less to trade with, so you earn less fees. We're getting max feed generation here at the top. The bid ask is the inverse of that if you ever heard the term DCA. This is one thing that's we used. And one of the things that I try to remember or tell people about this is D the bid ask is buy low, sell high.

That's the idea here. So, as the price goes down, you're buying more of the token at lower prices, and as it pumps, you're selling more of the token at higher prices. So, trading, buy low, sell high. That's it. Right? This is very commonly used in single-sided deployment, but you can use any of these with single-sided, meaning sold only or the other token only. You can do that. Okay. Now, you can stack strategies. Here's a common one because if you remember earlier whenever I said on the curve when the price swings out here to the outside you're not earning very many fees. Well, if you stack the spot and the curve together, what you're doing is you're adding a little bit more liquidity out here on the edges so that the price does swing, you're still earning a bit in fees so that you're not just getting nothing out here on the swings.

The same thing with the spot bit ask because in a pure bid ask here at the smallest point you're getting almost nothing in feed generation. So by adding a layer of spot, you're able to get a little bit more feed generation.
<!-- VIDEO_TRANSCRIPT_END -->

## Images
- Alt: What is a bin?
  - Source: https://www.lparmy.com/academy/Bin1.png
- Alt: What is a bin?
  - Source: https://www.lparmy.com/academy/Bin2.png
- Alt: DLMM bin step
  - Source: https://www.lparmy.com/academy/Bin3.png
- Alt: DLMM bin step
  - Source: https://www.lparmy.com/academy/Bin4.png
- Alt: DLMM bin step
  - Source: https://www.lparmy.com/academy/Bin5.png
- Alt: DLMM bin step fee generation
  - Source: https://www.lparmy.com/academy/Bin6.png
- Alt: DLMM bin step fee generation
  - Source: https://www.lparmy.com/academy/Bin7.png
- Alt: What bin step to choise?
  - Source: https://www.lparmy.com/academy/Bin8.png

## Lesson Content

### What You'll Learn

How the DLMM is different than a CLMM, the key unique features of the DLMM, what bins and bin steps are, the 3 basic liquidity shapes, and basic stacking strategy

-   Understand DLMM vs CLMM differences
-   Learn key DLMM features
-   Master bins and bin steps
-   Learn 3 basic liquidity shapes
-   Understand basic stacking strategy

### Key Insights

- Bins are the containers that hold liquidity
- Bin step is the difference in price between any 2 bins, defined by basis points
- 3 Basic liquidity shapes: SPOT, CURVE and BID-ASK

## Self-Check Quiz
Progress shown on page: 1 / 4
Question: What are bins in DLMM?
Options:
- Trading bots
- Containers that hold liquidity at specific price points
- The difference in price from one price to the next
- A junk container for bad tokens

## Next Module
- https://www.lparmy.com/academy/lesson-1-5-pools-vs-position
