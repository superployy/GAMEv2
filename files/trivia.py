import asyncio
import discord
from discord.ext import commands
from bot.utils.embeds import challenge_embed, trivia_embed, trivia_result_embed, error_embed, success_embed
from bot.utils.game_logic import get_trivia_questions
from bot.database.db_utils import get_or_create_player, update_player_stats, log_game


class ChallengeView(discord.ui.View):
    def __init__(self, challenger: discord.Member, challenged: discord.Member):
        super().__init__(timeout=60)
        self.challenger = challenger
        self.challenged = challenged
        self.accepted: bool | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.challenged.id:
            await interaction.response.send_message("This challenge isn't for you!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="✅ Accept", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.accepted = True
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="❌ Decline", style=discord.ButtonStyle.danger)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.accepted = False
        self.stop()
        await interaction.response.defer()


class AnswerView(discord.ui.View):
    """Four answer buttons; both players answer, we collect responses."""

    LABELS = ["A", "B", "C", "D"]

    def __init__(self, p1: discord.Member, p2: discord.Member):
        super().__init__(timeout=30)
        self.p1 = p1
        self.p2 = p2
        self.answers: dict[int, str] = {}  # user_id → letter

        for label in self.LABELS:
            btn = discord.ui.Button(label=label, style=discord.ButtonStyle.secondary)
            btn.callback = self._make_callback(label)
            self.add_item(btn)

    def _make_callback(self, letter: str):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in (self.p1.id, self.p2.id):
                await interaction.response.send_message("You're not in this game!", ephemeral=True)
                return
            if interaction.user.id in self.answers:
                await interaction.response.send_message("You already answered!", ephemeral=True)
                return
            self.answers[interaction.user.id] = letter
            await interaction.response.send_message(f"You answered **{letter}**!", ephemeral=True)
            if len(self.answers) == 2:
                self.stop()
        return callback


class Trivia(commands.Cog, name="Trivia"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _check_game_allowed(self, ctx: commands.Context) -> bool:
        from bot.database.db_utils import get_or_create_guild
        guild = await get_or_create_guild(ctx.guild.id)
        if not guild.trivia_enabled:
            await ctx.send(embed=error_embed("Game Disabled", "Trivia is disabled on this server."))
            return False
        if guild.game_channel_id and ctx.channel.id != guild.game_channel_id:
            await ctx.send(
                embed=error_embed("Wrong Channel", f"Games must be played in <#{guild.game_channel_id}>."),
                delete_after=10,
            )
            return False
        return True

    @commands.command(name="trivia")
    @commands.guild_only()
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def trivia(self, ctx: commands.Context, opponent: discord.Member, rounds: int = 5):
        """Challenge someone to Trivia. Usage: !trivia @user [rounds]"""
        if opponent.bot:
            return await ctx.send(embed=error_embed("Invalid Opponent", "You can't challenge a bot."))
        if opponent.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Invalid Opponent", "You can't challenge yourself."))
        rounds = max(1, min(rounds, 10))
        if not await self._check_game_allowed(ctx):
            return

        challenge_view = ChallengeView(ctx.author, opponent)
        msg = await ctx.send(
            content=opponent.mention,
            embed=challenge_embed(ctx.author, opponent, f"Trivia ({rounds} rounds)"),
            view=challenge_view,
        )
        await challenge_view.wait()

        if not challenge_view.accepted:
            await msg.edit(
                embed=error_embed("Challenge Declined", f"{opponent.display_name} declined the challenge."),
                view=None,
            )
            return

        await msg.edit(
            embed=success_embed("Trivia Starting!", f"Get ready! {rounds} rounds incoming."),
            view=None,
        )
        await asyncio.sleep(2)

        questions = get_trivia_questions(rounds)
        p1_score = 0
        p2_score = 0

        for i, q in enumerate(questions, 1):
            options_text = "\n".join(q["options"])
            embed = trivia_embed(
                f"{q['question']}\n\n{options_text}",
                q["category"],
                q["difficulty"],
                i,
                rounds,
            )
            answer_view = AnswerView(ctx.author, opponent)
            round_msg = await ctx.send(embed=embed, view=answer_view)
            await answer_view.wait()

            correct = q["answer"]
            p1_ans = answer_view.answers.get(ctx.author.id)
            p2_ans = answer_view.answers.get(opponent.id)

            result_lines = [f"✅ Correct answer: **{correct}**\n"]
            if p1_ans == correct:
                p1_score += 1
                result_lines.append(f"{ctx.author.mention}: ✅ Correct! ({p1_ans})")
            else:
                result_lines.append(f"{ctx.author.mention}: ❌ {'No answer' if not p1_ans else p1_ans}")

            if p2_ans == correct:
                p2_score += 1
                result_lines.append(f"{opponent.mention}: ✅ Correct! ({p2_ans})")
            else:
                result_lines.append(f"{opponent.mention}: ❌ {'No answer' if not p2_ans else p2_ans}")

            result_lines.append(f"\n📊 Score: {ctx.author.display_name} **{p1_score}** — **{p2_score}** {opponent.display_name}")

            await round_msg.edit(
                embed=discord.Embed(
                    description="\n".join(result_lines),
                    color=0x3498DB,
                ),
                view=None,
            )
            if i < rounds:
                await asyncio.sleep(3)

        # Final result
        await ctx.send(embed=trivia_result_embed(ctx.author, opponent, p1_score, p2_score, rounds))

        await get_or_create_player(ctx.author.id, ctx.author.display_name)
        await get_or_create_player(opponent.id, opponent.display_name)

        if p1_score > p2_score:
            await update_player_stats(ctx.author.id, "win", "trivia")
            await update_player_stats(opponent.id, "loss", "trivia")
            await log_game("trivia", ctx.guild.id, ctx.author.id, opponent.id, "win")
        elif p2_score > p1_score:
            await update_player_stats(opponent.id, "win", "trivia")
            await update_player_stats(ctx.author.id, "loss", "trivia")
            await log_game("trivia", ctx.guild.id, opponent.id, ctx.author.id, "win")
        else:
            await update_player_stats(ctx.author.id, "draw", "trivia")
            await update_player_stats(opponent.id, "draw", "trivia")
            await log_game("trivia", ctx.guild.id, None, None, "draw")


async def setup(bot: commands.Bot):
    await bot.add_cog(Trivia(bot))
